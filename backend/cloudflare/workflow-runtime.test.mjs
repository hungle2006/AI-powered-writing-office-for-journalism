import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {runtimeAction} from './workflow-runtime.mjs';
import {backgroundCandidatesSQL} from './workflow-background.mjs';
import {aiQuota} from './ai-quota.mjs';
const owner='11111111-1111-1111-1111-111111111111',other='22222222-2222-2222-2222-222222222222',pid='33333333-3333-3333-3333-333333333333',wid='44444444-4444-4444-4444-444444444444',now=1796860000;
const env={OFFICE_HARNESS_ENABLED:'1',OFFICE_AI_WORKFLOW_ENABLED:'1',OFFICE_AI_TASK_QUOTA_UNLIMITED:'1'};
function setup(settings=env){
 const sql=new DatabaseSync(':memory:');sql.exec('PRAGMA foreign_keys=ON');
 for(const f of ['schema.sql','migration-ai-ledger.sql','migration-ai-tasks.sql','migration-ai-reviews.sql','migration-ai-workflows.sql','migration-workflow-runtime.sql','migration-workflow-background.sql'])sql.exec(readFileSync(new URL('./'+f,import.meta.url),'utf8'));
 for(const id of [owner,other])sql.prepare('INSERT INTO users(id,email,password_hash) VALUES(?,?,?)').run(id,id+'@invalid','unused');
 sql.prepare("INSERT INTO projects(id,owner_id,payload) VALUES(?,?,'{}')").run(pid,owner);
 const db={prepare(s){return {bind(...p){return {first:async()=>sql.prepare(s).get(...p)||null,all:async()=>({results:sql.prepare(s).all(...p)}),run:async()=>sql.prepare(s).run(...p)}}}},async batch(stmts){sql.exec('BEGIN');try{const out=[];for(const stmt of stmts)out.push(await stmt.all());sql.exec('COMMIT');return out}catch(e){sql.exec('ROLLBACK');throw e}}};
 const call=(action,data={},who=owner,at=now)=>runtimeAction(db,settings,who,{action:'ai_workflow_runtime_'+action,workflow_id:wid,...data},at);
 return {sql,db,call};
}
function node(id,role='leo',deps=[],kind='tool',tool='statistics'){
 return {id,request_id:(id==='a'?'aaaaaaaa':id==='b'?'bbbbbbbb':'cccccccc')+'-1111-1111-1111-111111111111',role,kind,tool:kind==='tool'?tool:null,deps,parameters:kind==='tool'?{values:[1,2,3]}:{},instruction:'fixture',memory_ids:[],priority:0,...(kind==='model'?{route:{revision:1,auto:false,primary:{provider:'Groq',model:'fixture',connection:'vault-'+role+'-primary'},fallback:null}}:{})};
}
const create=nodes=>({project_id:pid,project_revision:1,project_sha256:'a'.repeat(64),goal:'Fixture task graph',nodes,priority:0});
async function prepare(call,task='a'){const wf=(await call('get')).workflow;const n=wf.nodes.find(n=>n.task_id===task);return call('prepare',{task_id:task,version:n.version,input_sha256:'b'.repeat(64)})}
async function claim(call,task='a',lease='c'.repeat(64)){const p=await prepare(call,task);return {result:await call('claim',{task_id:task,version:p.version,input_sha256:'b'.repeat(64),lease,phase:'computing'}),lease}}
test('additive migration preserves old project and validates graph/permissions/owner',async()=>{
 const {call,sql}=setup();await call('create',create([node('a')]));
 assert.equal(sql.prepare('SELECT COUNT(*) AS n FROM projects').get().n,1);
 await assert.rejects(call('get',{},other),{status:404});
 await assert.rejects(call('create',{...create([node('a')]),goal:'changed'}),{status:409});
 await assert.rejects(call('create',{...create([node('a','mia')]),workflow_id:crypto.randomUUID()}),{status:403});
 await assert.rejects(call('create',{...create([node('a','leo',['b']),node('b','leo',['a'])]),workflow_id:crypto.randomUUID()}),{status:400});
 assert.equal((await call('create',create([node('a')]))).workflow.nodes.length,1);
 assert.equal(sql.prepare('PRAGMA quick_check').get().quick_check,'ok');sql.close();
});
test('all 12 registered roles obey the tool admission matrix without dispatch',async()=>{
 const roles={
  atlas:['knowledge','review'],sofia:['native_search','search','evidence','knowledge'],
  leo:['evidence','statistics','knowledge'],oliver:['evidence','citation','knowledge'],
  mia:['evidence','knowledge'],noah:['evidence','statistics','knowledge'],
  eva:['evidence','knowledge','review'],kai:['evidence','citation','knowledge','review'],
  emma:['knowledge','review'],luna:['knowledge','review','publication'],
  hugo:['evidence','citation','statistics','knowledge','review'],iris:['citation','knowledge','review','publication'],
 };
 const tools=['native_search','search','evidence','citation','statistics','knowledge','review','publication'];
 const {call,sql}=setup();
 let admitted=0;
 try{
  for(const [role,allowed] of Object.entries(roles)){
   for(const tool of tools){
    const workflow_id=crypto.randomUUID();
    const data={...create([{...node('a',role,[],'tool',tool),request_id:crypto.randomUUID(),parameters:{}}]),workflow_id};
    if(allowed.includes(tool)){
     const {workflow}=await call('create',data);
     const [step]=workflow.nodes;
     assert.equal(step.role,role);
     assert.equal(step.tool,tool);
     assert.equal(step.attempts,0);
     assert.equal(step.result,null);
     admitted++;
    }else{
     await assert.rejects(call('create',data),{status:403,message:'Tool permission denied'},`${role}/${tool}`);
     await assert.rejects(call('get',{workflow_id}),{status:404});
    }
   }
  }
  assert.equal(admitted,38);
  assert.equal(sql.prepare('SELECT COUNT(*) AS n FROM ai_workflow_runtime_nodes WHERE attempts<>0').get().n,0);
 }finally{sql.close();}
});
test('prepared version comes from the returned D1 row, not optional write metadata',async()=>{
 const {call,db,sql}=setup({...env,OFFICE_HARNESS_BACKGROUND_ENABLED:'1',OFFICE_HARNESS_BACKGROUND_MODELS_ENABLED:'1'});
 try{
  await call('create',create([node('a','mia',[],'model')]));
  const original=db.prepare;
  db.prepare=s=>{
   const statement=original(s);
   if(!s.includes("SET state='waiting_approval',prepared_sha256="))return statement;
   return {bind(...args){
    const op=statement.bind(...args);
    return {...op,run:async()=>{await op.run();return {success:true,meta:{changes:0}};}};
   }};
  };
  const input={task_id:'a',version:1,input_sha256:'b'.repeat(64)};
  assert.deepEqual(await call('prepare',input),{prepared:true,version:2});
  const saved=(await call('get')).workflow.nodes[0];
  assert.equal(saved.state,'waiting_approval');
  assert.equal(saved.attempts,0);
  assert.equal(saved.input_sha256,input.input_sha256);
  await assert.rejects(call('prepare',input),{status:409});
 }finally{sql.close();}
});
test('one atomic claim wins; duplicate completion and stale leases cannot overwrite checkpoint',async()=>{
 const {call,sql}=setup();await call('create',create([node('a')]));const p=await prepare(call);
 const outcomes=await Promise.all([call('claim',{task_id:'a',version:p.version,input_sha256:'b'.repeat(64),lease:'c'.repeat(64),phase:'computing'}),call('claim',{task_id:'a',version:p.version,input_sha256:'b'.repeat(64),lease:'d'.repeat(64),phase:'computing'})]);
 assert.equal(outcomes.filter(x=>x.granted).length,1);
 const done={task_id:'a',lease:'c'.repeat(64),state:'completed',result:{schema:'office.harness-result.v1',scientific:{mean:2},llm_calls:0,ai_tokens:0,provider_outcome:'completed'}};
 await assert.rejects(call('finish',{...done,lease:'f'.repeat(64)}),{status:409});await call('finish',done);await assert.rejects(call('finish',done),{status:409});
 assert.equal((await call('get')).workflow.state,'completed');sql.close();
});
test('dependency gating, owner-wide parallel bound and project revisions are enforced',async()=>{
 const {call,sql}=setup();await call('create',create([node('a'),node('b'),node('c','leo',['a'])]));
 await assert.rejects(prepare(call,'c'),{status:409});await claim(call,'a');await claim(call,'b','d'.repeat(64));
 await call('finish',{task_id:'a',lease:'c'.repeat(64),state:'completed',result:{schema:'office.harness-result.v1',provider_outcome:'completed'}});await prepare(call,'c');
 sql.prepare('UPDATE projects SET revision=2 WHERE id=?').run(pid);
 await assert.rejects(call('claim',{task_id:'c',version:2,input_sha256:'b'.repeat(64),lease:'e'.repeat(64),phase:'computing'}),{status:409});sql.close();
});
test('cancelled in-flight work keeps outcome but never becomes completed or resumes',async()=>{
 const {call,sql}=setup();await call('create',create([node('a')]));await claim(call);
 await call('control',{command:'cancel',version:1});
 const end=await call('finish',{task_id:'a',lease:'c'.repeat(64),state:'completed',result:{schema:'office.harness-result.v1',provider_outcome:'completed'}});
 assert.equal(end.state,'cancelled');const wf=(await call('get')).workflow;assert.equal(wf.state,'cancelled');assert.equal(wf.nodes[0].result.provider_outcome,'completed');
 await assert.rejects(call('control',{command:'resume',version:2}),{status:409});sql.close();
});
test('pause/resume permits untouched tasks but expired dispatched tasks never replay',async()=>{
 const {call,sql}=setup();await call('create',create([node('a')]));await call('control',{command:'pause',version:1});await call('control',{command:'resume',version:2});await claim(call);
 const wf=(await call('get',{},owner,now+241)).workflow;assert.equal(wf.nodes[0].state,'retryable_error');await assert.rejects(prepare(call),{status:409});sql.close();
});
test('model tasks reuse old AI ledger and cannot reserve before runtime claim or after cancellation',async()=>{
 const {db,call,sql}=setup();const n=node('a','emma',[],'model');await call('create',create([n]));
 const req={action:'ai_task_reserve',workflow_id:wid,request_id:n.request_id,fingerprint:'d'.repeat(64),lease:'e'.repeat(64),role:'emma',prompt:'approved task'};
 await assert.rejects(aiQuota(db,owner,req,now,env),{status:409});await claim(call);
 assert.equal((await aiQuota(db,owner,req,now,env)).granted,true);await call('control',{command:'cancel',version:1});
 assert.equal((await call('gate',{request_id:n.request_id})).allowed,false);sql.close();
});
test('memory is project/owner scoped, version fenced, expiring and deletable',async()=>{
 const {db,sql}=setup();const data={project_id:pid,memory_id:'55555555-5555-5555-5555-555555555555',version:0,scope:'project',title:'fixture',content:'untrusted note',ttl:60};
 const call=(op,d={},who=owner,at=now)=>runtimeAction(db,env,who,{action:'ai_workflow_memory_'+op,...data,...d},at);
 assert.equal((await call('put')).version,1);await assert.rejects(call('put'),{status:409});await assert.rejects(call('list',{},other),{status:404});assert.equal((await call('list')).memories.length,1);
 await assert.rejects(call('delete',{version:2}),{status:409});await call('delete',{version:1});assert.equal((await call('list')).memories.length,0);await call('put');assert.equal((await call('list',{},owner,now+61)).memories.length,0);sql.close();
});
test('private memory is session fenced and listing never mutates expired rows',async()=>{
 const {db,sql}=setup(),key=crypto.randomUUID(),viewer=crypto.randomUUID(),peer=crypto.randomUUID();
 const data={project_id:pid,memory_id:key,version:0,scope:'session',title:'fixture',content:'private fixture',ttl:60};
 const call=(op,d={},at=now)=>runtimeAction(db,env,owner,{action:'ai_workflow_memory_'+op,...data,...d},at);
 await call('put',{viewer_session_id:viewer});
 assert.equal((await call('list',{viewer_session_id:viewer})).memories[0].memory_id,key);
 assert.deepEqual((await call('list',{viewer_session_id:peer})).memories,[]);
 assert.deepEqual((await call('list')).memories,[]);
 await assert.rejects(call('put',{scope:'project',version:1,viewer_session_id:peer}),{status:409});
 await assert.rejects(call('delete',{version:1,viewer_session_id:peer}),{status:409});
 assert.equal((await call('put',{version:1,viewer_session_id:viewer})).version,2);
 assert.deepEqual((await call('list',{viewer_session_id:viewer},now+60)).memories,[]);
 assert.equal(sql.prepare('SELECT COUNT(*) AS n FROM ai_workflow_memory WHERE memory_id=?').get(key).n,1);
 await assert.rejects(call('put',{version:2,viewer_session_id:viewer},now+60),{status:409});
 await assert.rejects(call('put',{viewer_session_id:viewer},now+60),{status:409});
 await call('put',{memory_id:crypto.randomUUID(),scope:'project'},now+60);
 assert.equal((await call('list',{},now+60)).memories.length,1);sql.close();
});
test('offline retry is manual, reapproved and bounded; model unknown outcome is never replayed',async()=>{
 const {call,sql}=setup();await call('create',create([node('a')]));for(let i=0;i<3;i++){const {lease}=await claim(call);await call('finish',{task_id:'a',lease,state:'retryable_error',error_code:'fixture',result:{schema:'office.harness-result.v1',error:'fixture'}});const n=(await call('get')).workflow.nodes[0];if(i<2){await call('retry',{task_id:'a',version:n.version});assert.equal((await call('get')).workflow.nodes[0].state,'queued')}else await assert.rejects(call('retry',{task_id:'a',version:n.version}),{status:409})}sql.close();
});
test('disabling Harness cannot bypass its request namespace through legacy model reservation',async()=>{
 const {call,db,sql}=setup(),n=node('a','emma',[],'model');await call('create',create([n]));await assert.rejects(aiQuota(db,owner,{action:'ai_task_reserve',request_id:n.request_id,fingerprint:'d'.repeat(64),lease:'e'.repeat(64),role:'emma',prompt:'fixture'},now,{...env,OFFICE_HARNESS_ENABLED:'0'}),{status:503});sql.close();
});
test('human rejection of a dependency fences offline tool dispatch as well as model dispatch',async()=>{
 const {call,sql}=setup(),a=node('a','emma',[],'model'),b=node('b','eva',['a'],'tool','review');await call('create',create([a,b]));await claim(call);await call('finish',{task_id:'a',lease:'c'.repeat(64),state:'completed',result:{schema:'office.harness-result.v1',text:'fixture'}});sql.prepare("INSERT INTO ai_request_ledger VALUES(?,?,?,?,?,2,'completed')").run(owner,a.request_id,'a'.repeat(64),'c'.repeat(64),now);sql.prepare("INSERT INTO ai_task_records(owner_id,request_id,role,prompt,draft) VALUES(?,?,?,'fixture','fixture')").run(owner,a.request_id,a.role);sql.prepare("INSERT INTO ai_task_reviews VALUES(?,?,?,'rejected',?)").run(owner,a.request_id,'a'.repeat(64),now);const p=await prepare(call,'b');assert.equal((await call('claim',{task_id:'b',version:p.version,input_sha256:'b'.repeat(64),lease:'e'.repeat(64),phase:'reviewing'})).granted,false);sql.close();
});
test('legacy standalone tasks remain reservable after object Harness plans exist',async()=>{
 const {call,db,sql}=setup();await call('create',create([node('a')]));const ordinary={action:'ai_task_reserve',request_id:'88888888-8888-8888-8888-888888888888',fingerprint:'a'.repeat(64),lease:'b'.repeat(64),role:'mia',prompt:'Standalone fixture after Harness creation'};assert.equal((await aiQuota(db,owner,ordinary,now,env)).granted,true);sql.close();
});

test('Native Search permission belongs to Sofia and checkpoints preserve native provenance',async()=>{
 const {call,sql}=setup(),web={...node('a','sofia',[],'tool','native_search'),parameters:{query:'example domain',approved_public_value:'example domain',limit:1}};await call('create',create([web]));await claim(call);await call('finish',{task_id:'a',lease:'c'.repeat(64),state:'completed',result:{schema:'office.harness-result.v1',native_search:{schema:'office.harness-native.v1',verification:'retrieved_not_fact_verified'},llm_calls:0,ai_tokens:0}});assert.equal((await call('get')).workflow.nodes[0].result.native_search.verification,'retrieved_not_fact_verified');await assert.rejects(call('create',{...create([{...web,role:'mia'}]),workflow_id:crypto.randomUUID()}),{status:403});sql.close();
});
test('assisted feature gate, deadline and attempt cap do not change Manual Harness',async()=>{
 const off=setup();
 await assert.rejects(off.call('create',{...create([node('a')]),execution_mode:'assisted'}),{status:503});
 off.sql.close();
 const {call,sql}=setup({...env,OFFICE_HARNESS_ASSISTED_ENABLED:'1'});
 const tooMany=Array.from({length:9},(_,i)=>({...node('a'),id:'step'+i,request_id:crypto.randomUUID()}));
 await assert.rejects(call('create',{...create(tooMany),execution_mode:'assisted'}),{status:400});
 const models=Array.from({length:4},(_,i)=>({...node('a','mia',[],'model'),id:'step'+i,request_id:crypto.randomUUID()}));
 await assert.rejects(call('create',{...create(models),execution_mode:'assisted'}),{status:400});
 await call('create',{...create([node('a'),node('b')]),execution_mode:'assisted'});
 const prepared=await prepare(call);
 await assert.rejects(call('claim',{task_id:'a',version:prepared.version,input_sha256:'b'.repeat(64),lease:'c'.repeat(64),phase:'computing'},owner,now+7200),{status:409});
 const run=await claim(call);assert.equal(run.result.granted,true);
 await call('finish',{task_id:'a',lease:run.lease,state:'failed',result:{schema:'office.harness-result.v1'}});
 const wf=(await call('get')).workflow;
 assert.equal(wf.execution_policy.model_dispatches_max,3);
 await assert.rejects(call('retry',{task_id:'a',version:wf.nodes[0].version}),{status:409});
 const later=(await call('get',{},owner,now+7200)).workflow;assert.equal(later.execution_policy.expired,true);
 assert.equal(later.nodes[0].attempts,1);sql.close();
});

test('empty Native Search can have one owner-scoped durable successor without copying approvals',async()=>{
 const settings={...env,OFFICE_HARNESS_ASSISTED_ENABLED:'1',OFFICE_HARNESS_RECOVERY_ENABLED:'1'};
 const {call,sql}=setup(settings);
 const graph=(query,offset)=>[
  {...node('native_search','sofia',[],'tool','native_search'),request_id:offset+'111111-1111-1111-1111-111111111111',parameters:{query,approved_public_value:query,limit:1}},
  {...node('assisted_draft','mia',['native_search'],'model'),request_id:offset+'222222-1111-1111-1111-111111111111'},
  {...node('review','eva',['assisted_draft'],'tool','review'),request_id:offset+'333333-1111-1111-1111-111111111111'},
 ];
 const original={...create(graph('empty query','ab')),execution_mode:'assisted'};
 const successor={...create(graph('edited query','ac')),execution_mode:'assisted',workflow_id:crypto.randomUUID(),recovery_from:wid};
 try{
  await call('create',original);
  await assert.rejects(call('create',successor),{status:409});
  const {lease}=await claim(call,'native_search');
  await call('finish',{task_id:'native_search',lease,state:'completed',result:{schema:'office.harness-result.v1',native_search:{packet:{schema:'office.web-evidence.v1',sources:[]}},llm_calls:0}});
  const parent=(await call('get')).workflow;
  await assert.rejects(call('create',{...successor,nodes:graph('empty query','ac')}),{status:409});
  await assert.rejects(call('create',{...successor,project_sha256:'d'.repeat(64)}),{status:409});
  await assert.rejects(call('create',successor,other),{status:404});
  const result=(await call('create',successor)).workflow;
  assert.deepEqual(result.recovery,{schema:'office.harness-recovery.v1',parent_workflow_id:wid,parent_search_version:parent.nodes.find(n=>n.task_id==='native_search').version,depth:1});
  assert.ok(result.nodes.every(n=>!n.input_sha256&&n.attempts===0&&n.result===null));
  assert.deepEqual((await call('get')).workflow,parent);
  assert.deepEqual((await call('get',{workflow_id:successor.workflow_id})).workflow,result);
  assert.deepEqual((await call('create',successor)).workflow,result,'identical create is idempotent');
  await assert.rejects(call('create',{...successor,workflow_id:crypto.randomUUID(),nodes:graph('other edited query','ad')}),{status:409});
  assert.equal(sql.prepare('PRAGMA foreign_key_check').all().length,0);
 }finally{sql.close()}
});

test('overview projects model and usage without returning checkpoint bodies or other owners',async()=>{
 const {call,sql}=setup(),a=node('a','mia',[],'model'),b=node('b');
 await call('create',create([a,b]));await claim(call,'a');
 const active=(await call('overview')).tasks.find(t=>t.task_id==='a');
 assert.equal(active.model,'fixture');assert.equal(active.usage,null);
 const usage={prompt_tokens:13,completion_tokens:5,total_tokens:18};
 await call('finish',{task_id:'a',lease:'c'.repeat(64),state:'completed',
  result:{schema:'office.harness-result.v1',model:'completed-model',text:'fixture private body',diagnostic:{usage}}});
 const out=await call('overview'),saved=out.tasks.find(t=>t.task_id==='a');
 assert.equal(saved.model,'completed-model');assert.deepEqual(saved.usage,usage);
 assert.equal(out.tasks.find(t=>t.task_id==='b').model,null);
 assert.doesNotMatch(JSON.stringify(out),/fixture private body/);
 assert.deepEqual((await call('overview',{},other)).tasks,[]);
 sql.close();
});

test('batched recovery restores the owned model draft and marks an expired tool unknown',async()=>{
 const {call,db,sql}=setup(),a=node('a','mia',[],'model'),b=node('b');
 await call('create',create([a,b]));await claim(call,'a');await claim(call,'b');
 for(const who of [owner,other]){
  sql.prepare("INSERT INTO ai_request_ledger VALUES(?,?,?,?,?,2,'completed')").run(who,a.request_id,'a'.repeat(64),'c'.repeat(64),now);
  sql.prepare("INSERT INTO ai_task_records(owner_id,request_id,role,prompt,draft,provider,model) VALUES(?,?,?,'fixture',?,'Groq','fixture')")
   .run(who,a.request_id,a.role,who===owner?'right draft':'wrong draft');
 }
 const originalBatch=db.batch, sizes=[];
 db.batch=async statements=>{sizes.push(statements.length);return originalBatch.call(db,statements)};
 const first=(await call('get',{},owner,now+241)).workflow;
 assert.deepEqual(sizes,[3]);assert.deepEqual(first.nodes.map(x=>[x.state,x.error_code]),[['completed',null],['retryable_error','outcome_unknown']]);
 assert.equal(first.nodes[0].result.text,'right draft');assert.equal(first.nodes[0].result.recovered,true);
 assert.deepEqual((await call('get',{},owner,now+241)).workflow,first);assert.deepEqual(sizes,[3]);
 await assert.rejects(call('get',{},other,now+241),{status:404});sql.close();
});

const background = {...env,OFFICE_HARNESS_BACKGROUND_ENABLED:'1'};
const approveBackground = version => ({task_id:'a',version,job_version:1,
 input_sha256:'b'.repeat(64),protocol:'office.harness-background.v1',free:true,consent:true});

test('background approval defaults off and never dispatches', async()=>{
 const {call,sql}=setup();await call('create',create([node('a')]));
 const p=await prepare(call);
 await assert.rejects(call('background_grant',approveBackground(p.version)),{status:503});
 assert.equal(sql.prepare('SELECT COUNT(*) n FROM ai_workflow_background_grants').get().n,0);
 sql.close();
});

test('exact background receipt is owner scoped, idempotent, and expires without renewal',async()=>{
 const {call,sql}=setup(background);await call('create',create([node('a')]));
 const p=await prepare(call),approval=approveBackground(p.version);
 await assert.rejects(call('background_grant',approval,other),{status:404});
 await assert.rejects(call('background_grant',{...approval,consent:false}),{status:400});
 await assert.rejects(call('background_grant',{...approval,input_sha256:'d'.repeat(64)}),{status:409});
 const grant=await call('background_grant',approval);
 assert.equal(grant.recorded,true);assert.equal(grant.newly_recorded,true);assert.equal(grant.dispatched,false);
 assert.deepEqual(await call('background_grant',approval,owner,now+10),{...grant,newly_recorded:false});
 await assert.rejects(call('background_grant',approval,owner,grant.expires_at),{status:409});
 const saved=(await call('get')).workflow.nodes[0];assert.equal(saved.state,'waiting_approval');
 assert.equal(saved.attempts,0);assert.equal(saved.version,p.version);
 assert.equal(sql.prepare('SELECT COUNT(*) n FROM ai_workflow_background_grants').get().n,1);
 sql.close();
});

test('a live receipt survives stale previews; expiry, control change and project revision still fence it',async()=>{
 const {call,sql}=setup(background);await call('create',create([node('a')]));
 const p=await prepare(call),grant=await call('background_grant',approveBackground(p.version));
 const rePreview={task_id:'a',version:p.version,input_sha256:'d'.repeat(64)};
 for(const hash of [rePreview.input_sha256,'b'.repeat(64)]){
  await assert.rejects(call('prepare',{...rePreview,input_sha256:hash}),{status:409});
 }
 const state=(await call('get')).workflow.nodes[0];
 assert.equal(state.version,p.version);
 assert.equal(state.background_expires_at,grant.expires_at);
 assert.equal((await call('background_candidates')).candidates.length,1);
 assert.equal(state.attempts,0);
 const newer=await call('prepare',rePreview,owner,grant.expires_at);
 await assert.rejects(call('background_grant',approveBackground(p.version),owner,grant.expires_at),{status:409});
 assert.equal(newer.version,p.version+1);
 await call('control',{command:'pause',version:1},owner,grant.expires_at+1);
 await call('control',{command:'resume',version:2},owner,grant.expires_at+2);
 const timestamp=grant.expires_at+3;
 const resumed=(await call('get',{},owner,timestamp)).workflow.nodes[0];
 const latest=await call('prepare',{...rePreview,version:resumed.version,input_sha256:'b'.repeat(64)},owner,timestamp);
 await assert.rejects(call('background_grant',approveBackground(latest.version),owner,timestamp),{status:409});
 const current={...approveBackground(latest.version),job_version:3};
 assert.equal((await call('background_grant',current,owner,timestamp)).recorded,true);
 assert.equal(sql.prepare('SELECT COUNT(*) n FROM ai_workflow_background_grants').get().n,1);
 sql.prepare('UPDATE projects SET revision=2 WHERE id=?').run(pid);
 await assert.rejects(call('background_grant',current,owner,timestamp),{status:409});
 sql.close();
});

test('background approval rejects a network tool, a model and independent memory input',async()=>{
 for(const spec of [node('a','sofia',[],'tool','native_search'),node('a','emma',[],'model'),
  {...node('a'),memory_ids:['55555555-5555-5555-5555-555555555555']}]){
  const {call,sql}=setup(background);
  await call('create',create([spec]));const p=await prepare(call);
  await assert.rejects(call('background_grant',approveBackground(p.version)),{status:409});
  sql.close();
 }
});

const bgClaim = (p,lease='c',task_id='a')=>({
 task_id,version:p.version,input_sha256:'b'.repeat(64),lease:lease.repeat(64),phase:'computing'
});

test('wake only sees exact live grants for its owner; an unapproved task cannot be claimed',async()=>{
 const {call,sql}=setup(background);await call('create',create([node('a')]));
 const p=await prepare(call),claim=bgClaim(p);assert.deepEqual((await call('background_candidates')).candidates,[]);
 assert.equal((await call('background_claim',claim)).granted,false);
 const grant=await call('background_grant',approveBackground(p.version));
 assert.deepEqual(JSON.parse(JSON.stringify((await call('background_candidates')).candidates)),
  [{workflow_id:wid,task_id:'a',version:p.version,input_sha256:'b'.repeat(64)}]);
 assert.deepEqual((await call('background_candidates',{},other)).candidates,[]);
 await assert.rejects(call('background_claim',claim,other),{status:404});
 await assert.rejects(call('background_claim',{...claim,phase:'writing'}),{status:409});
 assert.equal((await call('background_claim',claim,owner,grant.expires_at)).granted,false);
 assert.deepEqual((await call('background_candidates',{},owner,grant.expires_at)).candidates,[]);
 assert.equal((await call('get')).workflow.nodes[0].attempts,0);sql.close();
});

test('manual and background executors share one atomic lease and cannot replay after lost outcome',async()=>{
 const {call,sql}=setup(background);await call('create',create([node('a')]));
 const p=await prepare(call);await call('background_grant',approveBackground(p.version));
 const outcomes=await Promise.allSettled([call('background_claim',bgClaim(p,'c')),
  call('background_claim',bgClaim(p,'d')),call('claim',bgClaim(p,'e'))]);
 assert.equal(outcomes.filter(x=>x.status==='fulfilled'&&x.value.granted).length,1);
 assert.deepEqual((await call('background_candidates')).candidates,[]);
 const expired=(await call('get',{},owner,now+241)).workflow.nodes[0];
 assert.equal(expired.error_code,'outcome_unknown');assert.equal(expired.attempts,1);
 await assert.rejects(call('background_claim',bgClaim(p)),{status:409});sql.close();
});

test('background claim measures only elapsed time since exact approval; manual claim has no sample',async()=>{
 const {call,sql}=setup(background);
 await call('create',create([node('a'),node('b')]));
 const read=id=>JSON.parse(sql.prepare('SELECT events_json FROM ai_workflow_runtime_nodes WHERE owner_id=? AND workflow_id=? AND task_id=?').get(owner,wid,id).events_json);
 const pa=await prepare(call),pb=await prepare(call,'b');
 await call('background_grant',approveBackground(pa.version),owner,now+70);
 const replay=await call('background_grant',approveBackground(pa.version),owner,now+80);
 assert.equal(replay.approved_at,now+70);
 assert.equal((await call('background_claim',bgClaim(pa),owner,now+95)).granted,true);
 const events=read('a').filter(e=>Object.hasOwn(e,'approved_queue_wait_seconds'));
 assert.equal(events.length,1);
 assert.deepEqual([events[0].dispatch,events[0].timestamp,events[0].approved_queue_wait_seconds],
  ['background',now+95,25]);
 assert.equal((await call('claim',bgClaim(pb,'d','b'),owner,now+100)).granted,true);
 assert.equal(read('b').some(e=>Object.hasOwn(e,'approved_queue_wait_seconds')),false);
 sql.close();
});

test('background admission uses existing owner concurrency and cancel fences completion',async()=>{
 const {call,sql}=setup(background);await call('create',create([node('a'),node('b'),node('c')]));
 const pa=await prepare(call),pb=await prepare(call,'b'),pc=await prepare(call,'c');
 for(const [p,task_id] of [[pa,'a'],[pb,'b'],[pc,'c']]){
  await call('background_grant',{...approveBackground(p.version),task_id});
 }
 assert.equal((await call('background_candidates')).candidates.length,2);
 assert.equal((await call('background_claim',bgClaim(pa))).granted,true);
 assert.equal((await call('background_claim',bgClaim(pb,'d','b'))).granted,true);
 assert.equal((await call('background_claim',bgClaim(pc,'e','c'))).granted,false);
 await call('control',{command:'cancel',version:1});
 assert.deepEqual((await call('background_candidates')).candidates,[]);
 await assert.rejects(call('background_claim',bgClaim(pc,'e','c')),{status:409});
 const result=await call('finish',{task_id:'a',lease:'c'.repeat(64),state:'completed',
  result:{schema:'office.harness-result.v1',provider_outcome:'completed',llm_calls:0}});
 assert.equal(result.state,'cancelled');sql.close();
});

test('grant loses eligibility after project revision or control version changes',async()=>{
 const {call,sql}=setup(background);await call('create',create([node('a')]));
 const p=await prepare(call);await call('background_grant',approveBackground(p.version));
 sql.prepare('UPDATE ai_workflow_runtime_jobs SET version=version+1 WHERE owner_id=? AND workflow_id=?').run(owner,wid);
 assert.equal((await call('background_claim',bgClaim(p))).granted,false);
 assert.deepEqual((await call('background_candidates')).candidates,[]);
 const latest=await prepare(call);
 await call('background_grant',{...approveBackground(latest.version),job_version:2});
 sql.prepare('UPDATE projects SET revision=2 WHERE id=?').run(pid);
 await assert.rejects(call('background_claim',bgClaim(latest)),{status:409});
 assert.deepEqual((await call('background_candidates')).candidates,[]);sql.close();
});


test('idle wake reads only the indexed owner and unexpired receipt range',()=>{
 const {sql}=setup(background);
 const plan=sql.prepare('EXPLAIN QUERY PLAN '+backgroundCandidatesSQL).all(owner,now,now).map(row=>row.detail);
 assert.ok(plan.some(line=>/SEARCH g USING INDEX workflow_background_live \(owner_id=\? AND expires_at>\?\)/.test(line)),plan.join(' | '));
 assert.ok(!plan.some(line=>/^SCAN g\b/.test(line)),plan.join(' | '));
 sql.close();
});

test('resuming a live paused background claim preserves its original lease and consumes the owner slot',async()=>{
 const {call,sql}=setup(background);
 const sibling=crypto.randomUUID();
 await call('create',create([node('a')]));
 const p=await prepare(call);
 const approval=approveBackground(p.version),leased=bgClaim(p,'c');
 await call('background_grant',approval);
 assert.equal((await call('background_claim',leased)).granted,true);
 await call('control',{command:'pause',version:1},owner,now+1);
 await assert.rejects(call('control',{command:'resume',version:1},owner,now+2),{status:409});
 const siblingCall=(op,d)=>call(op,{...d,workflow_id:sibling},owner,now+2);
 await siblingCall('create',create([node('b'),node('c')]));
 assert.equal((await claim(siblingCall,'b')).result.granted,true);
 assert.equal((await claim(siblingCall,'c','d'.repeat(64))).result.granted,false);
 await call('control',{command:'resume',version:2},owner,now+3);
 const w=(await call('get',{},owner,now+4)).workflow;
 assert.equal(w.state,'analyzing');
 assert.equal(w.nodes[0].state,'computing');
 assert.equal(w.nodes[0].attempts,1);
 assert.equal(w.nodes[0].version,p.version+3);
 assert.deepEqual((await call('background_candidates',{},owner,now+4)).candidates,[]);
 await assert.rejects(call('background_claim',leased,owner,now+4),{status:409});
 const done={task_id:'a',lease:leased.lease,state:'completed',
  result:{schema:'office.harness-result.v1',scientific:{mean:2},provider_outcome:'completed'}};
 assert.equal((await call('finish',done,owner,now+5)).state,'completed');
 await assert.rejects(call('finish',done,owner,now+5),{status:409});
 assert.equal((await call('get',{},owner,now+5)).workflow.nodes[0].attempts,1);
 sql.close();
});

test('resuming an expired paused background claim holds the unknown result without preparing or retrying',async()=>{
 const {call,sql}=setup(background);await call('create',create([node('a')]));
 const p=await prepare(call);
 await call('background_grant',approveBackground(p.version));
 const leased=bgClaim(p);
 assert.equal((await call('background_claim',leased)).granted,true);
 await call('control',{command:'pause',version:1},owner,now+1);
 await call('control',{command:'resume',version:2},owner,now+241);
 const w=(await call('get',{},owner,now+242)).workflow,n=w.nodes[0];
 assert.equal(w.state,'retryable_error');
 assert.equal(n.error_code,'outcome_unknown');
 assert.equal(n.attempts,1);
 assert.equal(n.result,null);
 await assert.rejects(prepare(call),{status:409});
 await assert.rejects(call('retry',{task_id:'a',version:n.version},owner,now+243),{status:409});
 assert.deepEqual((await call('background_candidates',{},owner,now+243)).candidates,[]);
 sql.close();
});

test('a background checkpoint received during pause resumes its recorded outcome, not its worker',async()=>{
 for(const [state,error] of [['completed',null],['failed','http_400'],['retryable_error','outcome_unknown']]){
  const {call,sql}=setup(background);await call('create',create([node('a')]));
  const p=await prepare(call);
  await call('background_grant',approveBackground(p.version));
  const leased=bgClaim(p);
  assert.equal((await call('background_claim',leased)).granted,true);
  await call('control',{command:'pause',version:1},owner,now+1);
  // A legitimate failed result can still include an algorithm result, e.g. export budget exceeded.
  const result={schema:'office.harness-result.v1',scientific:{mean:2},provider_outcome:'completed'};
  assert.equal((await call('finish',{task_id:'a',lease:leased.lease,state,error_code:error,result},owner,now+2)).state,'paused');
  await call('control',{command:'resume',version:2},owner,now+3);
  const n=(await call('get',{},owner,now+4)).workflow.nodes[0];
  assert.equal(n.state,state);
  assert.equal(n.attempts,1);
  assert.equal(n.error_code,error);
  assert.deepEqual(n.result,result);
  if(error==='outcome_unknown')await assert.rejects(call('retry',{task_id:'a',version:n.version}),{status:409});
  assert.deepEqual((await call('background_candidates')).candidates,[]);
  sql.close();
 }
});
