// Isolated workerd/D1 fixture. Its outbound service intercepts every request.
import assert from 'node:assert/strict';
import {createHash,createHmac,randomUUID} from 'node:crypto';
import {mkdtempSync,readFileSync,readdirSync,rmSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {execFileSync} from 'node:child_process';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {runtimeAction} from '../../backend/cloudflare/workflow-runtime.mjs';
import {dispatch as cloudDispatch} from '../../backend/cloudflare/worker-google.mjs';
import {vaultAction} from '../../backend/cloudflare/ai-vault.mjs';
import {sha256} from '../../backend/cloudflare/workflow-background-model.mjs';
import {authorizeBoundCloudDispatch,reserveCloudCapacity,setCloudResourcePaused,authorizePlannedAppwrite,refreshAppwriteBudget} from '../../backend/cloudflare/cloud-resource-budget.mjs';
import {normalizeAppwriteObservation} from '../../services/cloud_resource_core/appwrite-observation.mjs';
import {refreshBrowserRunBudget,recordBrowserRunCleanup} from '../../backend/cloudflare/browser-run-budget.mjs';

assert.equal(process.argv.length, 3, 'Supply the isolated npm directory (see P1B_BACKGROUND_ACCEPTANCE.md)');
const local = createRequire(resolve(process.argv[2], 'package.json'));
assert.equal(local('miniflare/package.json').version, '5.20261208.1');
const {Miniflare} = local('miniflare');
const dir=fileURLToPath(new URL('../../backend/cloudflare',import.meta.url));
const capacitySchema='migration-cloud-resource-budget.sql';
const names=['schema.sql','migration-ai-ledger.sql','migration-ai-tasks.sql',
 'migration-ai-reviews.sql','migration-ai-workflows.sql','migration-workflow-runtime.sql',
 'migration-workflow-background.sql','migration-google-contract.sql','migration-ai-vault.sql',
 'migration-workflow-background-model.sql','migration-ai-provider-admission.sql','migration-research-runner-claims.sql',
 'migration-research-runner-checkpoints.sql','migration-research-runner-cancel-intents.sql','migration-ncbi-pmc-lease.sql',
 capacitySchema];
const migrations=JSON.parse(execFileSync('python',['-c',`
import json, sqlite3, sys
from pathlib import Path
out={}
for path in sys.argv[1:]:
    statements=[]
    stmt=''
    for line in Path(path).read_text().splitlines():
        if line.lstrip().startswith('--'): continue
        stmt += line + '\\n'
        if sqlite3.complete_statement(stmt):
            statements.append(' '.join(stmt.splitlines()))
            stmt=''
    assert not stmt.strip(), path
    out[Path(path).name]=statements
print(json.dumps(out))
`,...names.map(n=>dir+'/'+n)],{encoding:'utf8'}));
const owner=randomUUID(),other=randomUUID(),project=randomUUID(),wid=randomUUID(),email='owner@example.invalid';
const key='a'.repeat(64);
const env={OFFICE_HARNESS_ENABLED:'1',OFFICE_HARNESS_BACKGROUND_ENABLED:'1',
 OFFICE_GOOGLE_ALLOWED_EMAILS:email,OFFICE_HARNESS_WAKE_KEY:key,
 OFFICE_RESEARCH_RUNNER_JOURNAL_ENABLED:'1',OFFICE_NCBI_PMC_FULLTEXT_ENABLED:'1',OFFICE_AUTH_ENV:'preview',OFFICE_HMAC_KEY_V1:'b'.repeat(64)};
const deliveries=[];
let rejectDelivery=false;
const modules=Object.fromEntries(readdirSync(dir).filter(name=>name.endsWith('.mjs')&&!name.endsWith('.test.mjs'))
 .map(name=>[name,{type:'esm',contents:readFileSync(dir+'/'+name,'utf8')}]));
const bindings=Object.fromEntries(Object.entries(env).map(([name,value])=>[name,{type:'text',value}]));
const persistence=mkdtempSync(resolve(tmpdir(),'office-p1b-recovery-'));
const startWorker=()=>new Miniflare({enableDevRegistry:false,resourcePersistencePath:persistence,workers:[{
 config:{name:'p1b-isolated',compatibilityDate:'2026-11-01',compatibilityFlags:['fetch_redirect_error'],
  manifest:{mainModule:'worker-google.mjs',modulesRoot:dir,modules},
  env:{...bindings,DB:{type:'d1',id:'office-test-d1'}}},
 dev:{unsafeRegisterWorker:false,outboundService:{type:'fetcher',handler:async request=>{
   assert.equal(request.url,'https://ai-writing-office.vercel.app/api/cloud');
   assert.equal(request.method,'POST');
   const body=await request.text(),stamp=request.headers.get('X-Office-Wake-Time');
   const digest=createHash('sha256').update(body).digest('hex');
   const expected=createHmac('sha256',Buffer.from(key,'hex')).update('office.harness-wake.v1\n'+stamp+'\n'+digest).digest('hex');
   assert.equal(request.headers.get('X-Office-Wake-Signature'),expected);
   deliveries.push(JSON.parse(body));
   return new Response(null,{status:rejectDelivery?503:204});
 }}}}]});
let mf;
try{
 mf=startWorker();
 let db=await mf.getD1Database('DB');
 for(const name of names)for(const sql of migrations[name])await db.exec(sql);
 const q=(s,...params)=>db.prepare(s).bind(...params).run();
 // Exercise the staged helper through the actual local D1 API. These rows
 // are synthetic, isolated, and do not configure any outbound adapter.
 await q("INSERT INTO cloud_resource_budget (pool_id,unit,window_start_s,window_end_s,proof_expires_s,hard_stop_verified,limit_units,proof_observed_s,admission_paused) VALUES ('browser','browser_seconds',100,200,150,1,10,0,0), ('alternate','browser_seconds',100,200,150,1,10,0,0)");
 const capacity={jobId:'a'.repeat(64),poolId:'browser',nodeId:'browser-one',unit:'browser_seconds',units:6};
 const capOptions={enabled:true,now:120};
 const outcomes=await Promise.all([
     reserveCloudCapacity(db,capacity,capOptions),
     reserveCloudCapacity(db,{...capacity,jobId:'b'.repeat(64),nodeId:'browser-two'},capOptions),
 ]);
 assert.deepEqual(outcomes.sort(),['held','reserved']);
 const lostAck={
     prepare:sql=>({bind:(...params)=>({async run(){
         await q(sql,...params);
         throw Error('fixture acknowledgement lost');
     }})}),
 };
 const last={...capacity,jobId:'c'.repeat(64),units:4};
 assert.equal(await reserveCloudCapacity(lostAck,last,capOptions),'unknown');
 assert.equal(await reserveCloudCapacity(db,{...last,poolId:'alternate'},capOptions),'held');
 assert.equal(await reserveCloudCapacity(db,{...last,jobId:'d'.repeat(64),units:1},capOptions),'held');
 assert.equal((await db.prepare('SELECT SUM(units) AS units FROM cloud_resource_reservations').first()).units,10);
 console.log('PASS staged shared cloud capacity on isolated Workerd D1: exact cap and no alternate dispatch after unknown');
 const fakeAccount='a'.repeat(32), day=86400;
 const proof={accountId:fakeAccount,plan:'workers_free',hardStopVerified:true,activeSessions:0,
     observedAt:day+10,usedMillis:590001};
 const refreshOpts={enabled:true,expectedAccount:fakeAccount,now:day+11};
 const installed=await refreshBrowserRunBudget(db,proof,refreshOpts);
 assert.equal(installed.status,'refreshed');
 const req={...capacity,jobId:'e'.repeat(64),poolId:installed.poolId,units:8};
 const next={...req,jobId:'f'.repeat(64),units:1};
 assert.equal(await reserveCloudCapacity(db,req,{...refreshOpts,now:day+9}),'held');
 assert.equal(await reserveCloudCapacity(db,req,refreshOpts),'held');
 assert.equal(await setCloudResourcePaused(db,{poolId:installed.poolId,paused:false,expectedEpoch:0},refreshOpts),'resumed');
 assert.equal(await reserveCloudCapacity(db,req,refreshOpts),'reserved');
 const refreshed={...proof,observedAt:day+11,usedMillis:0};
 assert.equal((await refreshBrowserRunBudget(db,refreshed,refreshOpts)).status,'refreshed');
 assert.equal((await refreshBrowserRunBudget(db,proof,refreshOpts)).status,'held');
 assert.equal(await reserveCloudCapacity(db,next,refreshOpts),'held');
 const closure={accountId:fakeAccount,nodeId:req.nodeId,jobId:req.jobId,
     status:'confirmed_closed',receiptSha256:'7'.repeat(64)};
 assert.equal(await recordBrowserRunCleanup(db,{...closure,status:'unknown'},refreshOpts),'held');
 assert.equal(await recordBrowserRunCleanup(db,closure,refreshOpts),'recorded');
 assert.equal(await reserveCloudCapacity(db,next,{...refreshOpts,now:day+31}),'held');
 const afterCooldown={...refreshOpts,now:day+32};
 assert.equal(await reserveCloudCapacity(db,next,afterCooldown),'reserved');
 assert.equal(await recordBrowserRunCleanup(db,{...closure,jobId:next.jobId},afterCooldown),'held');
 assert.equal(await recordBrowserRunCleanup(db,{...closure,jobId:next.jobId,
     receiptSha256:'8'.repeat(64)},afterCooldown),'recorded');
 assert.equal(await reserveCloudCapacity(db,{...req,jobId:'1'.repeat(64),units:1},
     {...refreshOpts,now:day+53}),'held');
 const cutoff=day+86400, secondAccount='b'.repeat(32);
 const nearReset={...refreshOpts,expectedAccount:secondAccount,now:cutoff-2};
 const late=await refreshBrowserRunBudget(db,{...proof,accountId:secondAccount,
     observedAt:cutoff-2,usedMillis:0},nearReset);
 assert.equal(late.status,'refreshed');
 assert.equal(await setCloudResourcePaused(db,{poolId:late.poolId,paused:false,expectedEpoch:0},nearReset),'resumed');
 const lastSession={...req,jobId:'2'.repeat(64),poolId:late.poolId,units:2};
 assert.equal(await reserveCloudCapacity(db,lastSession,nearReset),'held');
 assert.equal(await reserveCloudCapacity(db,{...lastSession,units:1},nearReset),'reserved');
 console.log('PASS Workerd D1 Browser Run: exclusive occupancy, verified cleanup, pace, proof clock and reset margin');

 const liveIndex=await db.prepare("SELECT name FROM sqlite_master WHERE type='index' AND name='workflow_background_live'").first();
 assert.equal(liveIndex.name,'workflow_background_live');
 await q('INSERT INTO users(id,email,password_hash) VALUES(?,?,?)',owner,email,'fixture');
 await q('INSERT INTO users(id,email,password_hash) VALUES(?,?,?)',other,'other@example.invalid','fixture');
 await q('INSERT INTO office_google_accounts VALUES(?,?)',owner,'isolated-owner-fixture');
 await q("INSERT INTO projects(id,owner_id,payload) VALUES(?,?,'{}')",project,owner);
 // Use the existing runtime to write the exact approval and lease for each
 // synthetic task. The resource helper never installs or calls a provider.
 await q("INSERT INTO cloud_resource_budget (pool_id,unit,window_start_s,window_end_s,proof_expires_s,hard_stop_verified,limit_units,proof_observed_s,admission_paused) VALUES ('synthetic-requests','requests',100,200,150,1,10,0,0)");
 const parked=async (foreground=false,approveRoute=null)=>{
     const workflowId=randomUUID(),requestId=randomUUID(),lease='6'.repeat(64);
     const approvedPreview=approveRoute===null?null:await approveRoute(workflowId,requestId);
     const inputSha256=approvedPreview===null?'5'.repeat(64):await sha256(approvedPreview);
     const call=(action,params={},at=110)=>runtimeAction(db,env,owner,{
         action:'ai_workflow_runtime_'+action,workflow_id:workflowId,...params,
     },at);
     await call('create',{project_id:project,project_revision:1,project_sha256:'a'.repeat(64),goal:'Isolated resource fixture',
         priority:0,nodes:[{id:'stat',request_id:requestId,role:'leo',kind:'tool',tool:'statistics',
             deps:[],parameters:{values:[2,4,6]},instruction:'',memory_ids:[],priority:0}]},100);
     const prepared=await call('prepare',{task_id:'stat',version:1,input_sha256:inputSha256});
     const exact={task_id:'stat',version:prepared.version,input_sha256:inputSha256};
     await call('background_grant',{...exact,job_version:1,protocol:'office.harness-background.v1',free:true,consent:true});
     assert.equal((await call(foreground?'claim':'background_claim',{...exact,phase:'computing',lease})).granted,true);
     const claim={ownerId:owner,workflowId,taskId:'stat',requestId,version:prepared.version+1,lease,inputSha256};
     return {call,approvedPreview,request:{poolId:'synthetic-requests',nodeId:'fixture-only',unit:'requests',units:1,
         bindingSha256:'f1'.repeat(32),deadlineS:140,claim},
         finish:()=>call('finish',{task_id:'stat',lease,state:'failed',result:{error:'fixture_no_dispatch'}},130)};
 };
 const fixed={enabled:true,clock:()=>120};
 const current=await parked();
 const bound=current.request;
 for(const scope of [{ownerId:other},{version:bound.claim.version+1},{lease:'7'.repeat(64)},{inputSha256:'7'.repeat(64)}]){
     assert.equal(await authorizeBoundCloudDispatch(db,{...bound,claim:{...bound.claim,...scope}},fixed),'held');
 }
 const granted=await Promise.all(Array.from({length:8},()=>authorizeBoundCloudDispatch(db,bound,fixed)));
 assert.deepEqual(granted.sort(),['dispatch_granted',...Array(7).fill('held')]);
 await current.finish();
 const lostGrantAck={prepare:sql=>({bind:(...params)=>({
     run:()=>q(sql,...params),
     async first(){
         await db.prepare(sql).bind(...params).first();
         throw Error('fixture grant acknowledgement lost');
     },
 })})};
 const ambiguous=await parked();
 assert.equal(await authorizeBoundCloudDispatch(lostGrantAck,ambiguous.request,fixed),'unknown');
 assert.equal(await authorizeBoundCloudDispatch(db,ambiguous.request,fixed),'held');
 assert.equal(await authorizeBoundCloudDispatch(db,{...ambiguous.request,poolId:'alternate'},fixed),'held');
 await ambiguous.finish();
 const ended=await parked();
 const timed=[120,121,140];
 assert.equal(await authorizeBoundCloudDispatch(db,ended.request,{enabled:true,clock:()=>timed.shift()}),'held');
 assert.equal(await authorizeBoundCloudDispatch(db,ended.request,fixed),'held');
 await ended.finish();
 const stale=await parked();
 const cancelledAfterReservation={prepare:sql=>({bind:(...params)=>({
     async run(){
         const reply=await q(sql,...params);
         await q("UPDATE ai_workflow_runtime_jobs SET control='cancelled' WHERE owner_id=? AND workflow_id=?",
             owner,stale.request.claim.workflowId);
         return reply;
     },
     first:()=>db.prepare(sql).bind(...params).first(),
 })})};
 assert.equal(await authorizeBoundCloudDispatch(cancelledAfterReservation,stale.request,fixed),'held');
 await stale.finish();
 const foreground=await parked(true);
 assert.equal(await authorizeBoundCloudDispatch(db,foreground.request,fixed),'held');
 await foreground.finish();
 const slots=await db.prepare("SELECT COUNT(*) AS count, COUNT(dispatch_granted_at_s) AS consumed FROM cloud_resource_reservations WHERE pool_id='synthetic-requests'").first();
 assert.deepEqual(slots,{count:4,consumed:3});
 const stopped=await parked();
 await q("UPDATE cloud_resource_budget SET limit_units=20 WHERE pool_id='synthetic-requests'");
 const pauseNow={poolId:stopped.request.poolId,paused:true,expectedEpoch:0};
 let reserveAck=false;
 const pausedBetween={
     prepare(sql) {const p=db.prepare(sql); if(reserveAck)return p;
        return {bind(...params){return {async run(){
            const r=await p.bind(...params).run();
            reserveAck=true;
            assert.equal(await setCloudResourcePaused(db,pauseNow,capOptions),'paused');
            assert.equal(await setCloudResourcePaused(db,{...pauseNow,paused:false,expectedEpoch:1},capOptions),'resumed');
            return r;
        }}}};
     },
 };
 assert.equal(await authorizeBoundCloudDispatch(pausedBetween,stopped.request,fixed),'held');
 assert.equal(await authorizeBoundCloudDispatch(db,stopped.request,fixed),'held');
 await stopped.finish();
 console.log('PASS isolated Workerd D1: pool pause and resume block prior reservation without refund or replay');
 console.log('PASS isolated Workerd D1: real Harness claim, exact scope, one grant, cancellation fence, no foreground grant or replay');
 // Two distinct, canonical Harness leases (e.g. two Functions in one Free
 // organization) compete for the same synthetic compute headroom.
 const syntheticObservation={
     organizationId:'fixture',
     plan:{$id:'tier-0',price:0,requiresPaymentMethod:false,usagePerProject:false,executions:750000,GBHours:100},
     aggregation:{
         $id:'current',plan:'tier-0',from:new Date(100000).toISOString(),to:new Date(115000).toISOString(),
         $updatedAt:new Date(116000).toISOString(),usageExecutions:749995,
         resources:Object.entries({executions:749995,GBHours:99,executionsMBSeconds:11000,
             buildsMBSeconds:12000,functionsExecutions:749995,functionsExecutionsMBSeconds:11000,
             functionsBuildsMBSeconds:12000,videosEncodeMBSeconds:0,sandboxesMBSeconds:0})
             .map(([resourceId,value])=>({resourceId,value})),
     },
 };
 const observation=normalizeAppwriteObservation(syntheticObservation,{
     expectedOrganizationId:'fixture',expectedAggregationId:'current',windowStartS:100,windowEndS:200,nowS:120,
 });
 assert.equal(observation.remainingExecutions,5);
 const context={expectedOrganizationId:'fixture',expectedAggregationId:'current',
     windowStartS:100,windowEndS:200,nowS:120};
 const policy={organizationId:'fixture',maxExecutions:4,maxComputeMbSeconds:61440};
 const verifiedBound={organizationId:'fixture',aggregationId:'current',windowStartS:100,windowEndS:200,
     observedThroughS:observation.observedThroughS,validUntilS:149,hardStopVerified:true,meterUnitsVerified:true,
     executionsUpper:749996,computeUpperMbSeconds:359938560};
 const observeOnly={poolId:observation.poolId,paused:false,expectedEpoch:0};
 assert.equal(await refreshAppwriteBudget(db,syntheticObservation,{enabled:true,context,policy}),'held');
 assert.equal(await setCloudResourcePaused(db,observeOnly,capOptions),'held');
 assert.equal(await refreshAppwriteBudget(db,syntheticObservation,{enabled:true,context,policy,bound:verifiedBound}),'refreshed');
 assert.equal(await refreshAppwriteBudget(db,syntheticObservation,{enabled:true,context,policy,bound:verifiedBound}),'held');
 const stagedLimit=await db.prepare(`SELECT limit_units,compute_limit_mb_s,admission_paused
     FROM cloud_resource_budget WHERE pool_id='appwrite-org-fixture'`).first();
 assert.deepEqual(stagedLimit,{limit_units:4,compute_limit_mb_s:61440,admission_paused:1});
 const trustedRoute={nodeId:'appwrite-01',accountScope:'fixture',functionId:'fixture-function',
     deploymentId:'fixture-function-deployment',poolId:'appwrite-org-fixture',unit:'requests',units:1,maxDurationS:15};
 const wrapRoute=(workflowId,requestId)=>JSON.stringify([owner,{schema:'office.harness.v1',kind:'tool',tool:'statistics',
     workflow_id:workflowId,task_id:'stat',request_id:requestId,goal:'Thử Unicode 🧪',
     execution_route:{schema:'office.appwrite-route.v1',node_id:trustedRoute.nodeId,pool_id:trustedRoute.poolId,
         account_scope:trustedRoute.accountScope,function_id:trustedRoute.functionId,deployment_id:trustedRoute.deploymentId,
         wire_sha256:'f1'.repeat(32),deadline_s:140,max_duration_s:trustedRoute.maxDurationS,unit:'requests',units:1}}]);
 const toOperatorRequest=({request})=>({...request,poolId:trustedRoute.poolId,nodeId:trustedRoute.nodeId});
 const lateCompute=await parked(false,wrapRoute);
 const lateRequest=toOperatorRequest(lateCompute);
 assert.equal(await authorizeBoundCloudDispatch(db,lateRequest,fixed),'held');
 assert.equal(await setCloudResourcePaused(db,observeOnly,capOptions),'resumed');
 {
  const approved=trustedRoute, {nodeId,accountScope,poolId,deploymentId,functionId}=approved;
  const health={accountScope,deploymentId,enabled:true,healthy:true,busy:false,observedAt:119000,validUntil:140000};
  const proof2={accountScope,provider:'appwrite',unit:'requests',freeEntitled:true,hardStopVerified:true,
      paused:false,observedAt:119000,validUntil:149000,resetAt:200000,remaining:4,computeRemainingMbSeconds:61440};
  const planning={pins:{[nodeId]:{accountScope,deploymentId,poolId,functionId}},states:{[nodeId]:health},quotas:{[poolId]:proof2}};
  // Delay only the acknowledgement of a real D1 grant, not the SQL write.
  // The last fifteen floored seconds are not enough; the recorded grant is
  // irreversible, so another attempt with the same claim must also hold.
  let grantFinished=false;
  const laggedDb={prepare(sql) {
      const stmt=db.prepare(sql);
      if (!sql.includes('SET dispatch_granted_at_s')) return stmt;
      return {bind(...args) { return {async first() {
          const row=await stmt.bind(...args).first();
          assert.equal(row?.deadline_s,140);
          grantFinished=true;
          return row;
      }}; }};
  }};
  const lateOptions={...fixed,planning,approved,approvedPreview:lateCompute.approvedPreview};
  assert.equal(await authorizePlannedAppwrite(laggedDb,lateRequest,
      {...lateOptions,clock:()=>grantFinished ? 125 : 120}),'held');
  assert.equal(grantFinished,true);
  assert.equal(await authorizePlannedAppwrite(db,lateRequest,lateOptions),'held');
  console.log('PASS Appwrite late D1 acknowledgement burns one reservation and grants no dispatch');
  await lateCompute.finish();
  const firstCompute=await parked(false,wrapRoute), secondCompute=await parked(false,wrapRoute);
  const operatorRequests=[firstCompute,secondCompute].map(toOperatorRequest);
  const boundOptions={...fixed,planning,approved,approvedPreview:firstCompute.approvedPreview};
  let unexpectedD1=0;
  const noD1={prepare(){unexpectedD1++;throw Error('ineligible route touched D1')}};
  for(const [request,options] of [
      [operatorRequests[0],{...boundOptions,approvedPreview:undefined}],
      [operatorRequests[0],{...boundOptions,approvedPreview:secondCompute.approvedPreview}],
      [operatorRequests[0],{...boundOptions,approvedPreview:firstCompute.approvedPreview.replace('Thử','Edited')}],
      [operatorRequests[0],{...boundOptions,approved:{...approved,deploymentId:'new-deployment'}}],
      [operatorRequests[0],{...boundOptions,approved:{...approved,functionId:'different-function'},
         planning:{...planning,pins:{[nodeId]:{...planning.pins[nodeId],functionId:'different-function'}}}}],
      [{...operatorRequests[0],bindingSha256:'8'.repeat(64)},boundOptions],
      [{...operatorRequests[0],deadlineS:141},boundOptions],
      [operatorRequests[0],{...boundOptions,approved:{...approved,maxDurationS:16}}],
      // Fifteen seconds on the floored clock is not a full fifteen-second budget.
      [operatorRequests[0],{...boundOptions,clock:()=>125}],
      [operatorRequests[0],{...boundOptions,planning:{...planning,states:{[nodeId]:{...health,validUntil:135999}}}}],
      [operatorRequests[0],{...boundOptions,planning:{...planning,states:{[nodeId]:{...health,validUntil:120000}}}}],
      [operatorRequests[0],{...boundOptions,planning:{...planning,quotas:{[poolId]:{...proof2,accountScope:'other-org'}}}}],
      [operatorRequests[0],{...boundOptions,planning:{...planning,quotas:{[poolId]:{...proof2,validUntil:120001}}}}],
  ]){
      assert.equal(await authorizePlannedAppwrite(noD1,request,options),'held');
  }
  assert.equal(await authorizeBoundCloudDispatch(noD1,operatorRequests[0],fixed),'held');
  assert.equal(await authorizeBoundCloudDispatch(noD1,{...operatorRequests[0],poolId:'synthetic-requests'},fixed),'held');
  assert.equal(unexpectedD1,0);
  // Exact bytes without a matching owner grant or lease cannot write.
  const forged={...operatorRequests[0],claim:{...operatorRequests[0].claim,lease:'8'.repeat(64)}};
  assert.equal(await authorizePlannedAppwrite(db,forged,boundOptions),'held');
  const computeGrants=await Promise.all(operatorRequests.map((request,i)=>authorizePlannedAppwrite(db,request,
       {...boundOptions,approvedPreview:[firstCompute,secondCompute][i].approvedPreview})));
  assert.deepEqual(computeGrants.sort(),['dispatch_granted','held']);
  assert.equal(await authorizePlannedAppwrite(db,operatorRequests[0],boundOptions),'held');
  await firstCompute.finish();
  await secondCompute.finish();
  console.log('PASS routed Appwrite admission: exact owner preview binds Function/deployment, wire bytes and deadline; no replay');
 }
 const computeLedger=await db.prepare(`SELECT SUM(units) AS executions,SUM(compute_mb_s) AS compute,COUNT(*) AS count
     FROM cloud_resource_reservations WHERE pool_id='appwrite-org-fixture'`).first();
 assert.deepEqual(computeLedger,{executions:2,compute:61440,count:2});
 console.log('PASS isolated Workerd D1: Appwrite-shaped organization budget requires both verified meters and does not oversubscribe compute');
 let worker=await mf.getWorker();
 const pulse=async()=>assert.equal((await worker.scheduled({cron:'*/5 * * * *'})).outcome,'ok');
 await pulse(); assert.equal(deliveries.length,0);
 const now=Math.floor(Date.now()/1000);
 const ownerToken=createHash('sha256').update('runner-first-fixture').digest('hex');
 const secondToken=createHash('sha256').update('runner-second-fixture').digest('hex');
 await q('INSERT INTO office_google_sessions(token_hash,user_id,expires) VALUES(?,?,?),(?,?,?)',
  ownerToken,owner,now+3600,secondToken,owner,now+3600);
 const runnerClaim=(token_hash,expected_owner=owner,extra={})=>
  cloudDispatch({action:'research_runner_claim',token_hash,expected_owner,...extra},db,env);
 await assert.rejects(runnerClaim('8'.repeat(64)),{status:401});
 await assert.rejects(runnerClaim(ownerToken,other),{status:409});
 await assert.rejects(runnerClaim(ownerToken,owner,{query:'never persisted'}),{status:409});
 const race=await Promise.all([runnerClaim(ownerToken),runnerClaim(secondToken)]);
 assert.equal(race.filter(x=>x.claimed).length,1);
 assert.deepEqual(await runnerClaim(ownerToken),{claimed:false});
 const holds=(await db.prepare('SELECT * FROM research_runner_claims').all()).results;
 assert.equal(holds.length,1);
 assert.deepEqual(Object.keys(holds[0]).sort(),['expires_at','owner_id']);
 assert.equal(holds[0].owner_id,owner);
 assert.ok(holds[0].expires_at>=now+1800);
 await q('UPDATE research_runner_claims SET expires_at=? WHERE owner_id=?',now,owner);
 assert.deepEqual(await runnerClaim(secondToken),{claimed:true});
 console.log('PASS runner dispatch claim is atomic across sessions, owner-scoped and expires');

 const send=async data=>{
  const body=JSON.stringify(data),stamp=String(Math.floor(Date.now()/1000)),nonce=randomUUID().replaceAll('-','');
  const digest=createHash('sha256').update(body).digest('hex');
  const signature=createHmac('sha256',Buffer.from(env.OFFICE_HMAC_KEY_V1,'hex'))
   .update(['ai-writing-office:preview:v1','POST','/internal',stamp,nonce,digest].join('\n')).digest('hex');
  return mf.dispatchFetch('https://fixture.invalid/internal',{method:'POST',body,headers:{
   'Content-Type':'application/json','X-Office-Auth':'hmac-v1','X-Office-Timestamp':stamp,
   'X-Office-Nonce':nonce,'X-Office-Signature':signature}});
 };
 const ncbi=(mode,token_hash,nonce,expected_owner=owner)=>({action:'ncbi_pmc_lease_'+mode,token_hash,expected_owner,nonce});
 const ncbiRace=await Promise.all([send(ncbi('claim',ownerToken,'1'.repeat(32))),send(ncbi('claim',secondToken,'2'.repeat(32)))]);
 const ncbiResults=await Promise.all(ncbiRace.map(async res=>{assert.equal(res.status,200);return res.json()}));
 assert.equal(ncbiResults.filter(x=>x.claimed).length,1);
 const winning=ncbiResults[0].claimed?'1'.repeat(32):'2'.repeat(32);
 const losing=ncbiResults[0].claimed?'2'.repeat(32):'1'.repeat(32);
 assert.deepEqual(await (await send(ncbi('finish',secondToken,losing))).json(),{released:false});
 assert.equal((await send(ncbi('finish',secondToken,winning,other))).status,409);
 assert.deepEqual(await (await send(ncbi('finish',secondToken,winning))).json(),{released:true});
 assert.equal((await send({...ncbi('claim',secondToken,losing),query:'must not be stored'})).status,409);
 await q('UPDATE office_ncbi_pmc_lease SET available_at=?',now-1);
 assert.deepEqual(await (await send(ncbi('claim',secondToken,losing))).json(),{claimed:true});
 assert.deepEqual(await (await send(ncbi('finish',ownerToken,winning))).json(),{released:false});
 console.log('PASS signed NCBI slot is held across sessions; stale releases cannot unlock it');
 const journalData=(verb,token_hash=ownerToken,extra={})=>
  ({action:'research_runner_checkpoint_'+verb,token_hash,expected_owner:owner,...extra});
 const journalCall=async(verb,token_hash,extra,status=200)=>{
  const response=await send(journalData(verb,token_hash,extra));
  assert.equal(response.status,status);
  assert.equal(response.headers.get('Cache-Control'),'no-store');
  return response.json();
 };
 const attempt=(id)=>({attempt_id:id.repeat(64),destination_sha256:'d'.repeat(64),
  workflow_sha:'a'.repeat(40),query_sha256:'b'.repeat(64)});
 const firstAttempt=attempt('1'),competingAttempt=attempt('2'),nextAttempt=attempt('3');
 await assert.rejects(cloudDispatch(journalData('get'),db,{}),{status:401});
 await assert.rejects(cloudDispatch(journalData('get'),db,{...env,OFFICE_RESEARCH_RUNNER_JOURNAL_ENABLED:undefined}),{status:503});
 await journalCall('get','8'.repeat(64),{},401);
 await journalCall('get',ownerToken,{expected_owner:other},409);
 await journalCall('claim',ownerToken,{...firstAttempt,query:'unexpected plaintext'},400);
 assert.deepEqual(await journalCall('get'),{checkpoint:null});
 assert.deepEqual(await journalCall('claim',ownerToken,firstAttempt),{claimed:false},'Live legacy claim blocks journal claim');
 await q('UPDATE research_runner_claims SET expires_at=? WHERE owner_id=?',now,owner);
 await q("CREATE TRIGGER isolated_reject_runner_lock BEFORE UPDATE ON research_runner_claims BEGIN SELECT RAISE(ABORT,'test rollback'); END");
 await journalCall('claim',ownerToken,firstAttempt,500);
 assert.deepEqual(await journalCall('get'),{checkpoint:null},'Failed lock rolls back proposed journal');
 await q('DROP TRIGGER isolated_reject_runner_lock');
 const journalRace=await Promise.all([journalCall('claim',ownerToken,firstAttempt),
  journalCall('claim',secondToken,competingAttempt)]);
 assert.equal(journalRace.filter(x=>x.claimed).length,1);
 const winner=journalRace[0].claimed?firstAttempt:competingAttempt;
 const loser=journalRace[0].claimed?competingAttempt:firstAttempt;
 assert.deepEqual(await runnerClaim(secondToken),{claimed:false},'Journal claim blocks legacy dispatch');
 assert.deepEqual(await journalCall('claim',secondToken,winner),{claimed:false});
 const reopenedUnknown=(await journalCall('get',secondToken)).checkpoint;
 assert.equal(reopenedUnknown.dispatch_state,'unknown');
 assert.equal(reopenedUnknown.attempt_id,winner.attempt_id);
 assert.equal(reopenedUnknown.upstream_run_id,null);
 assert.equal(reopenedUnknown.expires_at-reopenedUnknown.created_at,1800);
 assert.deepEqual(Object.keys(reopenedUnknown).sort(),['attempt_id','created_at','dispatch_state','expires_at','upstream_run_id']);
 const journalFinish=(row,upstream_run_id)=>journalCall('finish',ownerToken,{attempt_id:row.attempt_id,upstream_run_id});
 assert.deepEqual(await journalFinish(loser,17),{recorded:false});
 const scope={destination_sha256:winner.destination_sha256,workflow_sha:winner.workflow_sha};
 const recoverRunner=(scopeOverride={})=>journalCall('recover',secondToken,{...scope,...scopeOverride});
 assert.deepEqual(await recoverRunner(),{checkpoint:{dispatch_state:'unknown',upstream_run_id:null,expires_at:reopenedUnknown.expires_at,query_sha256:null}});
 const cancellation={destination_sha256:winner.destination_sha256,workflow_sha:winner.workflow_sha,
  query_sha256:winner.query_sha256,upstream_run_id:42};
 const cancelRunner=(token_hash=ownerToken,extra={},status=200)=>
  journalCall('cancel_claim',token_hash,{...cancellation,...extra},status);
 assert.deepEqual(await cancelRunner(),{claimed:false},'An unknown dispatch cannot obtain a cancel permit');
 assert.deepEqual(await journalFinish(winner,42),{recorded:true,expires_at:reopenedUnknown.expires_at});
 await cancelRunner(ownerToken,{expected_owner:other},409);
 await cancelRunner('8'.repeat(64),{},401);
 await cancelRunner(ownerToken,{upstream_run_id:Number.MAX_SAFE_INTEGER+1},400);
 for(const changed of [{upstream_run_id:43},{workflow_sha:'e'.repeat(40)},
      {destination_sha256:'e'.repeat(64)},{query_sha256:'e'.repeat(64)}]){
  assert.deepEqual(await cancelRunner(ownerToken,changed),{claimed:false});
 }
 const cancellationRace=await Promise.all([cancelRunner(ownerToken),cancelRunner(secondToken)]);
 assert.equal(cancellationRace.filter(x=>x.claimed).length,1);
 const cancelMarker=await db.prepare('SELECT * FROM research_runner_cancel_intents').first();
 assert.deepEqual(cancelMarker,{owner_id:owner,attempt_id:winner.attempt_id});
 assert.deepEqual(await journalFinish(winner,43),{recorded:false});

 const call=(action,extra={},who=owner,at=now)=>runtimeAction(db,env,who,{action:'ai_workflow_runtime_'+action,workflow_id:wid,...extra},at);
 await call('create',{project_id:project,project_revision:1,project_sha256:'a'.repeat(64),
  goal:'Isolated test',priority:0,nodes:[{id:'stat',request_id:randomUUID(),role:'leo',kind:'tool',tool:'statistics',
  deps:[],parameters:{values:[2,4,6]},instruction:'',memory_ids:[],priority:0}]});
 const hash='b'.repeat(64);
 const p=await call('prepare',{task_id:'stat',version:1,input_sha256:hash});
 const exact={task_id:'stat',version:p.version,input_sha256:hash};
 await pulse();assert.equal(deliveries.length,0);
 await call('background_grant',{...exact,job_version:1,protocol:'office.harness-background.v1',free:true,consent:true});
 await assert.rejects(call('prepare',{...exact,input_sha256:'e'.repeat(64)}),{status:409});
 await pulse();assert.deepEqual(deliveries,[{action:'office.harness-wake.v1',owner_id:owner,candidates:[{workflow_id:wid,...exact}]}]);
 const opts={...exact,phase:'computing'};
 const both=await Promise.allSettled([call('background_claim',{...opts,lease:'c'.repeat(64)}),
   call('claim',{...opts,lease:'d'.repeat(64)})]);
 assert.equal(both.filter(x=>x.value?.granted===true).length,1);
 await pulse();assert.equal(deliveries.length,1);
 const n=await db.prepare('SELECT attempts,events_json FROM ai_workflow_runtime_nodes WHERE workflow_id=?').bind(wid).first();
 assert.equal(n.attempts,1);
 const samples=JSON.parse(n.events_json).filter(e=>Object.hasOwn(e,'approved_queue_wait_seconds'));
 assert.deepEqual(samples.map(e=>e.approved_queue_wait_seconds),both[0].value?.granted?[0]:[]);
 // Control commands must fence the exact grant even if nobody has an app tab open.
 const controlId=randomUUID();
 const control=(action,extra={})=>call(action,{workflow_id:controlId,...extra});
 await control('create',{project_id:project,project_revision:1,project_sha256:'a'.repeat(64),
  goal:'Control affects grants',priority:0,nodes:[{id:'stat',request_id:randomUUID(),role:'leo',
  kind:'tool',tool:'statistics',deps:[],parameters:{values:[2,4,6]},instruction:'',memory_ids:[],priority:0}]});
 const grant=async()=>{
  const {workflow}=await control('get');
  const prepared=await control('prepare',{task_id:'stat',version:workflow.nodes[0].version,input_sha256:hash});
  await control('background_grant',{task_id:'stat',version:prepared.version,input_sha256:hash,
   job_version:workflow.version,protocol:'office.harness-background.v1',free:true,consent:true});
  return workflow.version;
 };
 const firstVersion=await grant();
 await control('control',{command:'pause',version:firstVersion});
 await pulse();assert.equal(deliveries.length,1,'A paused grant must not wake');
 await assert.rejects(control('control',{command:'resume',version:firstVersion}),{status:409});
 await control('control',{command:'resume',version:firstVersion+1});
 await pulse();assert.equal(deliveries.length,1,'Resuming must not reuse the pre-pause grant');
 const resumedVersion=await grant();
 await control('control',{command:'cancel',version:resumedVersion});
 await pulse();assert.equal(deliveries.length,1,'Cancelled grant must not wake');
 const cancelled=await db.prepare('SELECT state,attempts FROM ai_workflow_runtime_nodes WHERE workflow_id=?').bind(controlId).first();
 assert.deepEqual(cancelled,{state:'cancelled',attempts:0});
 console.log('PASS workerd Cron entrypoint, D1 migration, exact signed wake, shared claim, pause/resume/cancel grant fencing');

 // Persist across actual workerd shutdown and startup, without any outbound service.
 // The first caller loses the response after D1 committed; the second stops after claim.
 const recoveryId=randomUUID();
 const newNode=(id,deps=[])=>({id,request_id:randomUUID(),role:'leo',kind:'tool',tool:'statistics',
  deps,parameters:{values:[2,4,6]},instruction:'',memory_ids:[],priority:0});
 const recovery=(action,extra={},at=now)=>call(action,{workflow_id:recoveryId,...extra},owner,at);
 await recovery('create',{project_id:project,project_revision:1,project_sha256:'a'.repeat(64),
  goal:'Persistent checkpoint recovery',priority:0,nodes:[newNode('saved'),newNode('dependent',['saved']),newNode('unknown')]});
 const prepareAndApprove=async task_id=>{
  const {version}=await recovery('prepare',{task_id,version:1,input_sha256:hash});
  const approval={task_id,version,input_sha256:hash};
  await recovery('background_grant',{...approval,job_version:1,protocol:'office.harness-background.v1',free:true,consent:true});
  return approval;
 };
 const saved=await prepareAndApprove('saved');
 await pulse();assert.equal(deliveries.length,2);
 const savedLease='e'.repeat(64);
 assert.equal((await recovery('background_claim',{...saved,phase:'computing',lease:savedLease})).granted,true);
 const result={schema:'office.harness-result.v1',scientific:{mean:4},llm_calls:0,ai_tokens:0};
 const finish={task_id:'saved',state:'completed',lease:savedLease,result};
 await recovery('finish',finish); // Deliberately discard the acknowledgment.
 const {version:dependentVersion}=await recovery('prepare',{task_id:'dependent',version:1,input_sha256:hash});
 await assert.rejects(recovery('background_grant',{task_id:'dependent',version:dependentVersion,input_sha256:hash,
  job_version:1,protocol:'office.harness-background.v1',free:true,consent:true}),{status:409});
 const unknown=await prepareAndApprove('unknown');
 await pulse();assert.equal(deliveries.length,3);
 const unknownClaim={...unknown,phase:'computing',lease:'f'.repeat(64)};
 assert.equal((await recovery('background_claim',unknownClaim)).granted,true);
 await recovery('control',{command:'pause',version:1},now+1);

 // Reapplying the additive schema must retain used quota and replay fences,
 // including while the serving Worker is rolled back without schema drops.
 const retainedState=async database=>({
  pools:(await database.prepare('SELECT * FROM cloud_resource_budget ORDER BY pool_id').all()).results,
  reservations:(await database.prepare('SELECT * FROM cloud_resource_reservations ORDER BY job_id').all()).results,
  nodes:(await database.prepare('SELECT * FROM ai_workflow_runtime_nodes WHERE owner_id=? AND workflow_id=? ORDER BY task_id')
   .bind(owner,recoveryId).all()).results,
 });
 const retained=await retainedState(db);
 assert.ok(retained.pools.some(row=>row.pool_id==='appwrite-org-fixture'));
 assert.ok(retained.reservations.some(row=>row.dispatch_granted_at_s!==null));
 assert.ok(retained.reservations.some(row=>row.cleanup_receipt_sha256!==null));
 assert.ok(retained.nodes.some(row=>row.task_id==='saved'&&row.result_json));
 assert.ok(retained.nodes.some(row=>row.task_id==='unknown'&&row.lease===unknownClaim.lease));
 for(let i=0;i<2;i++){
  for(const sql of migrations[capacitySchema])await db.exec(sql);
  assert.deepEqual(await retainedState(db),retained);
 }

 await mf.dispose();
 mf=startWorker();
 db=await mf.getD1Database('DB');
 assert.deepEqual(await retainedState(db),retained);
 console.log('PASS existing quota, dispatch/cleanup receipts and workflow checkpoint survive additive migration replay and Worker restart');
 assert.deepEqual(await runnerClaim(secondToken),{claimed:false},'Worker restart must not lose the dispatch guard');
 assert.deepEqual((await journalCall('get',secondToken)).checkpoint,{...reopenedUnknown,dispatch_state:'run_known',upstream_run_id:42});
 assert.deepEqual(await recoverRunner(),{checkpoint:{dispatch_state:'run_known',upstream_run_id:42,
  expires_at:reopenedUnknown.expires_at,query_sha256:winner.query_sha256}});
 assert.deepEqual(await recoverRunner({destination_sha256:'f'.repeat(64)}),{checkpoint:null});
 assert.deepEqual(await recoverRunner({workflow_sha:'f'.repeat(40)}),{checkpoint:null});
 assert.deepEqual(await cancelRunner(secondToken),{claimed:false},'Restart and lost response must not reopen cancel permit');
 await q('UPDATE research_runner_checkpoints SET created_at=?, expires_at=? WHERE owner_id=?',now-1801,now-1,owner);
 await q('UPDATE research_runner_claims SET expires_at=? WHERE owner_id=?',now-1,owner);
 assert.deepEqual(await journalCall('get',secondToken),{checkpoint:null});
 assert.deepEqual(await recoverRunner(),{checkpoint:null});
 assert.deepEqual(await journalFinish(winner,44),{recorded:false});
 assert.deepEqual(await cancelRunner(),{claimed:false});
 assert.deepEqual(await journalCall('claim',secondToken,winner),{claimed:false},'Expired attempt ID cannot claim its own replacement');
 assert.deepEqual(await journalCall('claim',secondToken,nextAttempt),{claimed:true});
 assert.deepEqual(await journalFinish(winner,45),{recorded:false},'Stale receipt cannot change a replacement attempt');
 assert.equal((await journalCall('get',ownerToken)).checkpoint.attempt_id,nextAttempt.attempt_id);
 const nextCheckpoint=(await journalCall('get',ownerToken)).checkpoint;
 assert.deepEqual(await journalFinish(nextAttempt,50),{recorded:true,expires_at:nextCheckpoint.expires_at});
 assert.deepEqual(await cancelRunner(),{claimed:false},'Old run cannot acquire a permit for the new attempt');
 assert.deepEqual(await cancelRunner(secondToken,{upstream_run_id:50}),{claimed:true});
 assert.deepEqual(await cancelRunner(ownerToken,{upstream_run_id:50}),{claimed:false});
 console.log('PASS signed runner journal: rollback, session recovery, expiry and one-shot cancellation across devices');
 worker=await mf.getWorker();
 const reopened=(await recovery('get')).workflow;
 const byName=flow=>Object.fromEntries(flow.nodes.map(node=>[node.task_id,node]));
 const first=byName(reopened);
 assert.equal(first.saved.state,'completed');
 assert.deepEqual(first.saved.result,result);
 assert.equal(first.saved.attempts,1);
 assert.equal(reopened.control,'paused');
 assert.equal(first.unknown.state,'paused');
 await assert.rejects(recovery('control',{command:'resume',version:1},now+2),{status:409});
 await recovery('control',{command:'resume',version:2},now+2);
 const resumed=byName((await recovery('get',{},now+3)).workflow);
 assert.equal(resumed.unknown.state,'computing');
 assert.equal(resumed.unknown.attempts,1);
 assert.equal(resumed.dependent.state,'queued');
 assert.equal(first.dependent.state,'paused');
 assert.equal(first.dependent.attempts,0);
 await pulse();assert.equal(deliveries.length,3,'Restart must not rediscover a dispatched receipt or auto-approve a dependent');
 await assert.rejects(recovery('finish',finish),{status:409});

 // Use the same clock as the existing lease predicate without waiting four wall-clock minutes.
 const later=now+241;
 const after=byName((await recovery('get',{},later)).workflow);
 assert.equal(after.unknown.state,'retryable_error');
 assert.equal(after.unknown.error_code,'outcome_unknown');
 assert.equal(after.unknown.result,null);
 assert.equal(after.unknown.attempts,1);
 await assert.rejects(recovery('retry',{task_id:'unknown',version:after.unknown.version},later),{status:409});
 await assert.rejects(recovery('background_claim',unknownClaim,later),{status:409});
 assert.equal((await recovery('background_claim',{...unknownClaim,version:after.unknown.version},later)).granted,false);
 const second=byName((await recovery('get',{},later+1)).workflow);
 assert.deepEqual(second.unknown,after.unknown,'Reopen is not a second reconciliation or dispatch');
 assert.equal(second.saved.attempts,1);
 assert.equal(second.dependent.attempts,0);
 await pulse();assert.equal(deliveries.length,3,'Unknown effects are not replayed after lease expiry');
 console.log('PASS persistent workerd restart, saved checkpoint recovery, unknown lease fencing, and fresh dependent consent boundary');

 // Exercise the real HTTP approval entrypoint and ctx.waitUntil in workerd.
 // There is no timer or second scheduler: only a newly committed exact receipt
 // invokes the existing signed wake; a duplicate receipt cannot trigger it again.
 const token='7'.repeat(64),immediateId=randomUUID();
 await q('INSERT INTO office_google_sessions(token_hash,user_id,expires) VALUES(?,?,?)',token,owner,now+3600);
 const immediate=(action,extra={})=>call(action,{workflow_id:immediateId,...extra},owner,Math.floor(Date.now()/1000));
 await immediate('create',{project_id:project,project_revision:1,project_sha256:'a'.repeat(64),
  goal:'Immediate exact wake',priority:0,nodes:[newNode('stat')]});
 const ip=await immediate('prepare',{task_id:'stat',version:1,input_sha256:hash});
 const approved={action:'ai_workflow_runtime_background_grant',token_hash:token,
  workflow_id:immediateId,task_id:'stat',version:ip.version,input_sha256:hash,
  job_version:1,protocol:'office.harness-background.v1',free:true,consent:true};
 assert.equal((await send({...approved,consent:false})).status,400);
 assert.equal(deliveries.length,3,'Rejected consent must not wake');
 rejectDelivery=true;
 const approvedResponse=await send(approved);
 assert.equal(approvedResponse.status,200);
 assert.equal((await approvedResponse.json()).newly_recorded,true);
 // Await the actual waitUntil effect with a bounded local-only observation.
 for(let attempt=0;attempt<80&&deliveries.length<4;attempt++)await new Promise(resolve=>setTimeout(resolve,25));
 assert.equal(deliveries.length,4,'New consent sends immediately without Cron');
 assert.equal(deliveries.at(-1).candidates[0].workflow_id,immediateId);
 assert.equal((await (await send(approved)).json()).newly_recorded,false);
 assert.equal(deliveries.length,4,'Idempotent consent must not create another immediate wake');
 rejectDelivery=false;
 await pulse();assert.equal(deliveries.length,5,'Scheduled recovery retains a committed grant after failed delivery');
 const exactImmediate={task_id:'stat',version:ip.version,input_sha256:hash,phase:'computing',lease:'8'.repeat(64)};
 assert.equal((await immediate('background_claim',exactImmediate)).granted,true);
 await pulse();assert.equal(deliveries.length,5,'Shared lease fences duplicate immediate and Cron delivery');
 console.log('PASS authenticated immediate wake, exact consent, duplicate suppression and scheduled failed-delivery recovery');

 // A delayed duplicate of the original approval or wake cannot reopen a
 // completed node or replace the checkpoint saved by the winning lease.
 const immediateResult={schema:'office.harness-result.v1',scientific:{mean:4},llm_calls:0,ai_tokens:0};
 await immediate('finish',{task_id:'stat',state:'completed',lease:exactImmediate.lease,result:immediateResult});
 const receipt=()=>db.prepare(
  'SELECT state,attempts,result_json,events_json FROM ai_workflow_runtime_nodes WHERE owner_id=? AND workflow_id=? AND task_id=?'
 ).bind(owner,immediateId,'stat').first();
 const committed=await receipt();
 assert.equal(committed.state,'completed');
 assert.equal(committed.attempts,1);
 assert.deepEqual(JSON.parse(committed.result_json),immediateResult);
 assert.equal((await send(approved)).status,409,'An old approval no longer matches the completed task');
 await assert.rejects(immediate('background_claim',exactImmediate),{status:409});
 await pulse();
 assert.equal(deliveries.length,5,'Cron cannot redispatch a finished step');
 assert.deepEqual(await receipt(),committed,'Rejected deliveries cannot change the stored checkpoint or event history');
 console.log('PASS completed checkpoint remains unchanged after late approval, wake and Cron');

 // Enable the optional model lane only inside the isolated fixture. Rehearse its durable capsule
 // and service scope in isolated workerd/D1, never sending a provider request.
 await call('get',{},owner,Math.floor(Date.now()/1000)+241); // Fence the initial lost test lease.
 Object.assign(env,{OFFICE_HARNESS_BACKGROUND_MODELS_ENABLED:'1',OFFICE_AI_PROVIDER_QUOTA_ENABLED:'1',
  OFFICE_AI_VAULT_KEY_V1:'9'.repeat(64),OFFICE_AI_TASK_QUOTA_UNLIMITED:'1',
  OFFICE_AI_PROVIDER_LIMITS:JSON.stringify([{provider:'Groq',model:'fixture',rpm:2,tpm:50000,rpd:4,tpd:100000,
   approved_until:Math.floor(Date.now()/1000)+86400,free_confirmed:true}])});
 for(const [name,value] of Object.entries(env))bindings[name]={type:'text',value};
 await vaultAction(db,env,owner,{action:'ai_vault_save',role:'mia',revision:0,auto:false,free_confirmed:true,
  primary:{provider:'Groq',model:'fixture',api_key:'isolated-fixture-key'},fallback:null},Math.floor(Date.now()/1000));
 const modelId=randomUUID(),requestId=randomUUID(),reviewRequestId=randomUUID();
 const model=(action,extra={})=>call(action,{workflow_id:modelId,...extra},owner,Math.floor(Date.now()/1000));
 const route={revision:1,auto:false,primary:{provider:'Groq',model:'fixture',connection:'vault-mia-primary'},fallback:null};
 await model('create',{project_id:project,project_revision:1,project_sha256:'a'.repeat(64),goal:'Exact model fixture',priority:9,
  nodes:[{id:'draft',request_id:requestId,role:'mia',kind:'model',tool:null,deps:[],parameters:{},
   instruction:'Exact model fixture',memory_ids:[],priority:0,route},
   {id:'review',request_id:reviewRequestId,role:'mia',kind:'model',tool:null,deps:['draft'],parameters:{},
    instruction:'Review the saved draft.',memory_ids:[],priority:0,route}]});
 const review=async(token_hash=ownerToken)=>{
  const response=await send({action:'ai_workflow_runtime_get',token_hash,workflow_id:modelId});
  assert.equal(response.status,200);
  return (await response.json()).workflow.nodes.find(n=>n.task_id==='review');
 };
 const reviewHash='9'.repeat(64);
 const firstReview=await review();
 assert.equal(firstReview.state,'waiting_dependency');
 const rejectEarlyReview=()=>assert.rejects(model('prepare',{task_id:'review',version:firstReview.version,
  input_sha256:reviewHash}),{status:409,message:'Dependencies unfinished'});
 await rejectEarlyReview();
 const canonical=value=>Array.isArray(value)?value.map(canonical):value&&typeof value==='object'
  ?Object.fromEntries(Object.keys(value).sort().map(name=>[name,canonical(value[name])])):value;
 const spaced=value=>Array.isArray(value)?'['+value.map(spaced).join(', ')+']':value&&typeof value==='object'
  ?'{'+Object.keys(value).sort().map(name=>JSON.stringify(name)+': '+spaced(value[name])).join(', ')+'}':JSON.stringify(value);
 const modelPayload={role:'mia',mode:'task',task:'Exact approved model task.',free:true,consent:true,save_history:true,
  vault_owner:owner,vault_revision:1,primary:route.primary,auto:false,fallback:null};
 const modelPreview={schema:'office.harness.v1',workflow_id:modelId,task_id:'draft',request_id:requestId,
  agent_id:'mia',kind:'model',tool:null,parameters:{},project_revision:1,payload:modelPayload,
  background_model_policy:{schema:'office.harness-background-model.v1',harness_assisted:false,
   max_output_tokens:4096,system_prompt_utf8_bytes:100,reserved_tokens:5000,
   system_prompt_sha256:'a'.repeat(64),policy_sha256:'b'.repeat(64)},
  background_model_account_fingerprint:await sha256(spaced(modelPayload))};
 const modelConsent=JSON.stringify(canonical([owner,modelPreview])),modelHash=await sha256(modelConsent);
 const mp=await model('prepare',{task_id:'draft',version:1,input_sha256:modelHash});
 await mf.dispose();mf=startWorker();db=await mf.getD1Database('DB');worker=await mf.getWorker();
 let beforeModel=deliveries.length;
 const modelApproved={action:'ai_workflow_runtime_background_grant',token_hash:token,workflow_id:modelId,
  task_id:'draft',version:mp.version,input_sha256:modelHash,job_version:1,
  protocol:'office.harness-background.v1',free:true,consent:true,model_consent_json:modelConsent};
 const modelApproval=await send(modelApproved);
 assert.equal(modelApproval.status,200);
 assert.equal((await modelApproval.json()).newly_recorded,true);
 assert.equal(deliveries.length,beforeModel,'Model receipt must await Cron rather than the short HTTP waitUntil window');
 // An HTTP Statistics grant must not dispatch a higher-priority model.
 const statWhileModelId=randomUUID();
 const stillStat=(action,extra={})=>call(action,{workflow_id:statWhileModelId,...extra},owner,Math.floor(Date.now()/1000));
 await stillStat('create',{project_id:project,project_revision:1,project_sha256:'a'.repeat(64),
  goal:'Immediate Statistics alongside an approved model',priority:0,nodes:[newNode('stat')]});
 const sp=await stillStat('prepare',{task_id:'stat',version:1,input_sha256:hash});
 const sa=await send({...approved,workflow_id:statWhileModelId,version:sp.version});
 assert.equal(sa.status,200,await sa.clone().text());
 for(let attempt=0;attempt<80&&deliveries.length===beforeModel;attempt++)await new Promise(resolve=>setTimeout(resolve,25));
 assert.equal(deliveries.length,beforeModel+1);
 assert.deepEqual(deliveries.at(-1).candidates.map(c=>c.workflow_id),[statWhileModelId],
  'HTTP wake must not deliver a model scheduled for Cron');
 const sl='3'.repeat(64);
 assert.equal((await stillStat('background_claim',{task_id:'stat',version:sp.version,input_sha256:hash,phase:'computing',lease:sl})).granted,true);
 await stillStat('finish',{task_id:'stat',state:'completed',lease:sl,result:immediateResult});
 beforeModel++;
 await pulse();assert.equal(deliveries.length,beforeModel+1);
 assert.deepEqual(deliveries.at(-1).candidates.map(c=>c.workflow_id),[modelId]);
 const modelCandidate={workflow_id:modelId,task_id:'draft',version:mp.version,input_sha256:modelHash};
 const scopedModel=async(operation,data)=>{
  const response=await send({action:'harness_background_scope',owner_id:owner,candidate:modelCandidate,operation,data});
  assert.equal(response.status,200,await response.clone().text());return response.json();
 };
 assert.deepEqual(await scopedModel('ai_workflow_runtime_background_payload',{workflow_id:modelId,task_id:'draft'}),
  {model:true,preview:modelPreview});
 const modelLease='6'.repeat(64);
 assert.equal((await scopedModel('ai_workflow_runtime_background_claim',{...modelCandidate,lease:modelLease,phase:'writing'})).granted,true);
 const accountArgs={request_id:requestId,fingerprint:modelPreview.background_model_account_fingerprint,
  lease:'5'.repeat(64),workflow_id:modelId,role:'mia',prompt:modelPayload.task};
 assert.equal((await scopedModel('ai_task_reserve',accountArgs)).granted,true);
 const providerArgs={request_id:requestId,fingerprint:accountArgs.fingerprint,lease:accountArgs.lease,
  role:'mia',mode:'task',provider:'Groq',model:'fixture',vault_revision:1,connection:'vault-mia-primary',
  reserved_tokens:5000,system_prompt_utf8_bytes:100,max_output_tokens:4096};
 assert.equal((await scopedModel('ai_provider_reserve',providerArgs)).granted,true);
 assert.equal((await scopedModel('ai_provider_reserve',providerArgs)).granted,false);
 await pulse();assert.equal(deliveries.length,beforeModel+1,'Claimed model receipt must never wake again');
 console.log('PASS optional exact model capsule, Cron-only single candidate, encrypted vault binding and shared provider admission on workerd/D1 (no inference)');

 // Simulate a timeout followed by a delayed authoritative ledger receipt,
 // then drop the Harness completion acknowledgement by restarting workerd.
 const modelNode=async token_hash=>{
  const response=await send({action:'ai_workflow_runtime_get',token_hash,workflow_id:modelId});
  assert.equal(response.status,200);
  return (await response.json()).workflow.nodes[0];
 };
 await q('UPDATE ai_workflow_runtime_nodes SET expires_at=? WHERE owner_id=? AND workflow_id=? AND task_id=?',
  Math.floor(Date.now()/1000)-1,owner,modelId,'draft');
 const unknownDraft=await modelNode(ownerToken);
 assert.equal(unknownDraft.state,'retryable_error');
 assert.equal(unknownDraft.error_code,'outcome_unknown');
 assert.equal(unknownDraft.result,null);
 assert.equal(unknownDraft.attempts,1);
 await rejectEarlyReview();
 await pulse();assert.equal(deliveries.length,beforeModel+1);
 const draft='Bản nháp đã lưu: 12 điểm phần trăm.';
 const savedLedger=await scopedModel('ai_task_finish',{request_id:requestId,fingerprint:accountArgs.fingerprint,
  lease:accountArgs.lease,status:'completed',draft,provider:'Groq',model:'fixture'});
 assert.equal(savedLedger.status,'completed');

 await mf.dispose();mf=startWorker();db=await mf.getD1Database('DB');worker=await mf.getWorker();
 const [recoveredDraft, concurrentRead]=await Promise.all([modelNode(secondToken),modelNode(ownerToken)]);
 assert.equal(recoveredDraft.state,'completed');
 assert.equal(recoveredDraft.error_code,null,'A recovered draft cannot still be reported as outcome unknown');
 assert.equal(recoveredDraft.attempts,1);
 assert.equal(recoveredDraft.version,unknownDraft.version+1);
 assert.deepEqual(recoveredDraft.result,{schema:'office.harness-result.v1',text:draft,provider:'Groq',model:'fixture',
  recovered:true,verification:'draft_requires_human_review'});
 assert.deepEqual(recoveredDraft.events.slice(0,-1),unknownDraft.events);
 assert.equal(recoveredDraft.events.at(-1).state,'completed');
 assert.deepEqual(concurrentRead,recoveredDraft);
 assert.deepEqual(await modelNode(ownerToken),recoveredDraft);
 assert.equal((await db.prepare('SELECT COUNT(*) AS n FROM ai_provider_admissions WHERE owner_id=? AND request_id=?')
  .bind(owner,requestId).first()).n,1);
 await pulse();assert.equal(deliveries.length,beforeModel+1,'Recovery does not send another wake');
 console.log('PASS recovered model draft replaces the current timeout state after workerd restart (fixture ledger, no inference)');

 // Recovery unblocks preparation, never execution. A peer session can open the
 // dependent step, but draft consent remains scoped to the original node.
 const recoveredReview=await review(secondToken);
 assert.equal(recoveredReview.attempts,0);
 const preparedReview=await model('prepare',{task_id:'review',version:recoveredReview.version,input_sha256:modelHash});
 assert.equal(preparedReview.prepared,true);
 const staleConsent=await send({...modelApproved,task_id:'review',version:preparedReview.version});
 assert.equal(staleConsent.status,409);
 assert.match(await staleConsent.text(),/Model consent does not match task/);
 const pendingReview=await review(secondToken);
 assert.equal(pendingReview.state,'waiting_approval');
 assert.equal(pendingReview.attempts,0);
 assert.equal((await db.prepare('SELECT COUNT(*) AS n FROM ai_workflow_background_grants WHERE owner_id=? AND workflow_id=? AND task_id=?')
  .bind(owner,modelId,'review').first()).n,0);
 assert.equal((await db.prepare('SELECT COUNT(*) AS n FROM ai_provider_admissions WHERE owner_id=? AND request_id=?')
  .bind(owner,reviewRequestId).first()).n,0);
 await pulse();assert.equal(deliveries.length,beforeModel+1,'Dependent review needs fresh consent before any Cron wake');
 console.log('PASS recovered draft unblocks dependent model preview but cannot transfer its grant (no inference)');

 // Explicitly approve a NEW payload on the second owner session. After the
 // Worker restarts, only this node is dispatched, and its own receipt recovers.
 const reviewPayload={...modelPayload,task:'Review this exact saved draft: '+draft};
 const reviewFingerprint=await sha256(spaced(reviewPayload));
 const reviewPreview={...modelPreview,task_id:'review',request_id:reviewRequestId,payload:reviewPayload,
  background_model_account_fingerprint:reviewFingerprint};
 const reviewConsent=JSON.stringify(canonical([owner,reviewPreview])),reviewDigest=await sha256(reviewConsent);
 const rp=await model('prepare',{task_id:'review',version:pendingReview.version,input_sha256:reviewDigest});
 assert.equal(rp.prepared,true);
 const exactReviewApproval={...modelApproved,token_hash:secondToken,task_id:'review',
  version:rp.version,input_sha256:reviewDigest,model_consent_json:reviewConsent};
 const firstReviewGrant=await send(exactReviewApproval);
 assert.equal(firstReviewGrant.status,200,await firstReviewGrant.clone().text());
 assert.equal((await firstReviewGrant.json()).newly_recorded,true);
 assert.equal(deliveries.length,beforeModel+1,'The second approval is also Cron-only');
 assert.ok(Number.isSafeInteger((await review()).background_expires_at));

 // Move only the fixture grant window, preserving a valid 15-minute receipt.
 // The restarted Worker, APIs, and Cron still use their normal wall clock.
 const past=Math.floor(Date.now()/1000)-1;
 await q('UPDATE ai_workflow_background_grants SET approved_at=?,expires_at=? WHERE owner_id=? AND workflow_id=? AND task_id=?',
  past-900,past,owner,modelId,'review');
 await mf.dispose();mf=startWorker();db=await mf.getD1Database('DB');worker=await mf.getWorker();
 await pulse();
 assert.equal(deliveries.length,beforeModel+1,'Expired review must not dispatch after restart');
 const expiredReview=await review(secondToken);
 assert.equal(expiredReview.background_expires_at,undefined);
 assert.equal(expiredReview.state,'waiting_approval');
 assert.equal(expiredReview.attempts,0);
 assert.equal(expiredReview.result,null);
 const expiredReplay=await send(exactReviewApproval);
 assert.equal(expiredReplay.status,409,'Replaying exact expired consent cannot extend it');
 assert.equal((await db.prepare('SELECT expires_at FROM ai_workflow_background_grants WHERE owner_id=? AND workflow_id=? AND task_id=?')
  .bind(owner,modelId,'review').first()).expires_at,past);
 assert.equal((await db.prepare('SELECT COUNT(*) AS n FROM ai_provider_admissions WHERE owner_id=? AND request_id=?')
  .bind(owner,reviewRequestId).first()).n,0);
 assert.deepEqual(await modelNode(secondToken),recoveredDraft);

 const renewedReview=await model('prepare',{task_id:'review',version:expiredReview.version,input_sha256:reviewDigest});
 assert.equal(renewedReview.prepared,true);
 assert.ok(renewedReview.version>rp.version);
 const oldGrantAfterPreview=await send(exactReviewApproval);
 assert.equal(oldGrantAfterPreview.status,409,'A new preview does not authorize the old receipt');
 await pulse();
 assert.equal(deliveries.length,beforeModel+1,'Fresh preview alone cannot dispatch');
 const freshReviewGrant=await send({...exactReviewApproval,version:renewedReview.version});
 assert.equal(freshReviewGrant.status,200,await freshReviewGrant.clone().text());
 assert.equal((await freshReviewGrant.json()).newly_recorded,true);
 assert.equal(deliveries.length,beforeModel+1,'Renewed approval also waits for Cron');
 console.log('PASS expired dependent model grant cannot wake or renew itself; new preview and approval required (fixture)');

 await mf.dispose();mf=startWorker();db=await mf.getD1Database('DB');worker=await mf.getWorker();
 await pulse();
 assert.equal(deliveries.length,beforeModel+2);
 const reviewCandidate={workflow_id:modelId,task_id:'review',version:renewedReview.version,input_sha256:reviewDigest};
 const [deliveredReview]=deliveries.at(-1).candidates;
 assert.equal(deliveries.at(-1).candidates.length,1);
 for(const [field,value] of Object.entries(reviewCandidate))assert.equal(deliveredReview[field],value);
 const scopedReview=async(operation,data)=>{
  const response=await send({action:'harness_background_scope',owner_id:owner,candidate:reviewCandidate,operation,data});
  assert.equal(response.status,200,await response.clone().text());return response.json();
 };
 assert.deepEqual(await scopedReview('ai_workflow_runtime_background_payload',{workflow_id:modelId,task_id:'review'}),
  {model:true,preview:reviewPreview});
 assert.equal((await scopedReview('ai_workflow_runtime_background_claim',{...reviewCandidate,
  lease:'8'.repeat(64),phase:'writing'})).granted,true);
 const reviewAccount={...accountArgs,request_id:reviewRequestId,fingerprint:reviewFingerprint,
  lease:'7'.repeat(64),prompt:reviewPayload.task};
 assert.equal((await scopedReview('ai_task_reserve',reviewAccount)).granted,true);
 const reviewAdmission={...providerArgs,request_id:reviewRequestId,fingerprint:reviewFingerprint,lease:reviewAccount.lease};
 assert.equal((await scopedReview('ai_provider_reserve',reviewAdmission)).granted,true);
 // Pause from the session that did not approve this step. Its already
 // admitted provider may finish the ledger, but the workflow remains paused.
 const reviewWorkflow=async token_hash=>{
  const response=await send({action:'ai_workflow_runtime_get',token_hash,workflow_id:modelId});
  assert.equal(response.status,200);
  return (await response.json()).workflow;
 };
 const reviewControl=(token_hash,command,version)=>send({
  action:'ai_workflow_runtime_control',token_hash,workflow_id:modelId,command,version});
 const running=(await reviewWorkflow(ownerToken));
 assert.equal(running.nodes.find(n=>n.task_id==='review').state,'writing');
 assert.equal((await reviewControl(ownerToken,'pause',running.version)).status,200);
 assert.equal((await reviewControl(secondToken,'resume',running.version)).status,409);
 const paused=await reviewWorkflow(secondToken);
 assert.equal(paused.control,'paused');
 const pausedReview=paused.nodes.find(n=>n.task_id==='review');
 assert.equal(pausedReview.state,'paused');
 assert.equal(pausedReview.attempts,1);
 await pulse();assert.equal(deliveries.length,beforeModel+2,'Pause does not re-dispatch the admitted review');
 const finishedReview='Đã đọc đúng bản nháp fixture.';
 assert.equal((await scopedReview('ai_task_finish',{request_id:reviewRequestId,fingerprint:reviewFingerprint,
  lease:reviewAccount.lease,status:'completed',draft:finishedReview,provider:'Groq',model:'fixture'})).status,'completed');

 const pausedAfterReceipt=await review(secondToken);
 assert.equal(pausedAfterReceipt.state,'paused');
 assert.equal(pausedAfterReceipt.result,null,'An authoritative provider receipt cannot unpause the workflow');
 assert.equal((await reviewControl(secondToken,'resume',paused.version)).status,200);

 // Recover via each owner session; the earlier draft stays immutable.
 await mf.dispose();mf=startWorker();db=await mf.getD1Database('DB');worker=await mf.getWorker();
 const savedReview=await review(secondToken);
 assert.equal(savedReview.state,'completed');
 assert.equal(savedReview.result.text,finishedReview);
 assert.equal(savedReview.attempts,1);
 assert.deepEqual(await review(ownerToken),savedReview);
 assert.deepEqual(await modelNode(ownerToken),recoveredDraft);
 const admissions=await db.prepare('SELECT request_id, COUNT(*) AS n FROM ai_provider_admissions WHERE owner_id=? AND request_id IN (?,?) GROUP BY request_id')
  .bind(owner,requestId,reviewRequestId).all();
 assert.deepEqual(Object.fromEntries(admissions.results.map(({request_id,n})=>[request_id,n])),{[requestId]:1,[reviewRequestId]:1});
 await pulse();assert.equal(deliveries.length,beforeModel+2,'Both completed stages stay closed without replay');
 console.log('PASS distinct model steps survive cross-session pause/resume and Worker restarts (fixture, no inference)');

 // The restart fixture above uses two pre-existing sessions. Retire both
 // sessions and go through the signed gateway login contract again. A fresh
 // session for the same linked subject may read both durable receipts but
 // must not inherit old request admission or cause another dispatch.
 const beforeLogout=await reviewWorkflow(ownerToken);
 const getWith=token_hash=>send({action:'ai_workflow_runtime_get',token_hash,workflow_id:modelId});
 for(const token_hash of [ownerToken,secondToken]){
  const logout=await send({action:'logout',token_hash});
  assert.equal(logout.status,200);
  assert.deepEqual(await logout.json(),{ok:true});
 }
 await mf.dispose();mf=startWorker();db=await mf.getD1Database('DB');worker=await mf.getWorker();
 const sameCheckpoint=async()=>{
  const records=await db.prepare('SELECT task_id, state, attempts, result_json, events_json FROM ai_workflow_runtime_nodes WHERE owner_id=? AND workflow_id=? ORDER BY task_id').bind(owner,modelId).all();
  return records.results;
 };
 const beforeFreshRead=await sameCheckpoint();
 for(const token_hash of [ownerToken,secondToken]){
  const denied=await getWith(token_hash);
  assert.equal(denied.status,401);
  assert.equal(denied.headers.get('Cache-Control'),'no-store');
  assert.equal((await denied.json()).workflow,undefined);
 }
 const freshToken=createHash('sha256').update('fixture-new-device-owner').digest('hex');
 const freshLogin=(sub,token_hash)=>send({action:'google_login',email,sub,token_hash});
 const wrongToken=createHash('sha256').update('fixture-unlinked-google-subject').digest('hex');
 assert.equal((await freshLogin('not-the-linked-subject',wrongToken)).status,403);
 assert.equal((await getWith(wrongToken)).status,401);
 const fresh=await freshLogin('isolated-owner-fixture',freshToken);
 assert.equal(fresh.status,200);
 assert.equal((await fresh.json()).user.id,owner);
 const recoveredFresh=await getWith(freshToken);
 assert.equal(recoveredFresh.status,200);
 assert.equal(recoveredFresh.headers.get('Cache-Control'),'no-store');
 assert.deepEqual((await recoveredFresh.json()).workflow,beforeLogout);
 assert.equal((await getWith(ownerToken)).status,401,'Fresh login must not revive the revoked old session');
 assert.deepEqual(await sameCheckpoint(),beforeFreshRead,'Fresh login and read must not change either checkpoint');
 assert.deepEqual((await db.prepare('SELECT request_id, COUNT(*) AS n FROM ai_provider_admissions WHERE owner_id=? AND request_id IN (?,?) GROUP BY request_id')
  .bind(owner,requestId,reviewRequestId).all()).results,admissions.results);
 await pulse();assert.equal(deliveries.length,beforeModel+2,'Fresh authentication cannot replay completed work');
 console.log('PASS revoked sessions denied after Workerd restart; newly authenticated linked subject recovers both exact receipts without checkpoint changes or replay');



} finally{
 try{await mf?.dispose();}finally{rmSync(persistence,{recursive:true,force:true});}
}
