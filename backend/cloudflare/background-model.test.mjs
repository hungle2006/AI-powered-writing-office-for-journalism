import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {runtimeAction} from './workflow-runtime.mjs';
import {backgroundScope} from './workflow-wake.mjs';
import {vaultAction} from './ai-vault.mjs';
import {sha256} from './workflow-background-model.mjs';
import {providerAdmission,providerLimits} from './ai-provider-admission.mjs';

const owner='11111111-1111-1111-1111-111111111111',other='22222222-2222-2222-2222-222222222222';
const project='33333333-3333-3333-3333-333333333333',wid='44444444-4444-4444-4444-444444444444',now=1796860000;
const canonical=value=>Array.isArray(value)?value.map(canonical):value&&typeof value==='object'
 ?Object.fromEntries(Object.keys(value).sort().map(key=>[key,canonical(value[key])])):value;
const compact=value=>JSON.stringify(canonical(value));
const spaced=value=>Array.isArray(value)?'['+value.map(spaced).join(', ')+']':value&&typeof value==='object'
 ?'{'+Object.keys(value).sort().map(key=>JSON.stringify(key)+': '+spaced(value[key])).join(', ')+'}':JSON.stringify(value);

async function setup({dependent=false}={}){
 const sql=new DatabaseSync(':memory:');sql.exec('PRAGMA foreign_keys=ON');
 for(const name of ['schema.sql','migration-google-contract.sql','migration-ai-ledger.sql','migration-ai-tasks.sql',
  'migration-ai-reviews.sql','migration-ai-vault.sql','migration-ai-workflows.sql','migration-workflow-runtime.sql',
  'migration-workflow-background.sql','migration-workflow-background-model.sql','migration-ai-provider-admission.sql'])
  sql.exec(readFileSync(new URL(name,import.meta.url),'utf8'));
 const db={prepare(text){return {bind(...params){return {
  first:async()=>sql.prepare(text).get(...params)||null,
  all:async()=>({results:sql.prepare(text).all(...params)}),
  run:async()=>sql.prepare(text).run(...params)}}}},async batch(stmts){
   sql.exec('BEGIN');try{const rows=[];for(const stmt of stmts)rows.push(await stmt.all());sql.exec('COMMIT');return rows;}
   catch(error){sql.exec('ROLLBACK');throw error;}
  }};
 const env={OFFICE_HARNESS_ENABLED:'1',OFFICE_HARNESS_BACKGROUND_ENABLED:'1',
  OFFICE_HARNESS_BACKGROUND_MODELS_ENABLED:'1',OFFICE_AI_PROVIDER_QUOTA_ENABLED:'1',
  OFFICE_GOOGLE_ALLOWED_EMAILS:'owner@example.invalid',OFFICE_HARNESS_WAKE_KEY:'a'.repeat(64),
  OFFICE_AI_VAULT_KEY_V1:'b'.repeat(64),OFFICE_AI_TASK_QUOTA_UNLIMITED:'1',
  OFFICE_AI_PROVIDER_LIMITS:JSON.stringify([{provider:'Groq',model:'fixture',rpm:2,tpm:50000,rpd:4,tpd:100000,
   approved_until:now+86400,free_confirmed:true}])};
 for(const [id,email] of [[owner,'owner@example.invalid'],[other,'other@example.invalid']])
  sql.prepare('INSERT INTO users(id,email,password_hash) VALUES(?,?,?)').run(id,email,'fixture');
 sql.prepare('INSERT INTO office_google_accounts VALUES(?,?)').run(owner,'fixture-owner');
 sql.prepare("INSERT INTO projects(id,owner_id,payload) VALUES(?,?,'{}')").run(project,owner);
 const save=()=>vaultAction(db,env,owner,{action:'ai_vault_save',role:'mia',revision:0,auto:false,free_confirmed:true,
  primary:{provider:'Groq',model:'fixture',api_key:'fixture-key-do-not-send'},fallback:null},now);
 await save();
 const call=(action,extra={},at=now)=>runtimeAction(db,env,owner,{action:'ai_workflow_runtime_'+action,workflow_id:wid,...extra},at);
 const model={id:'draft',request_id:'55555555-5555-5555-5555-555555555555',role:'mia',kind:'model',tool:null,
  deps:[],parameters:{},instruction:'Draft',memory_ids:[],priority:0,route:{revision:1,auto:false,
   primary:{provider:'Groq',model:'fixture',connection:'vault-mia-primary'},fallback:null}};
 const prior={...model,id:'prior',request_id:'66666666-6666-6666-6666-666666666666'};
 const independent={id:'stats',request_id:'77777777-7777-7777-7777-777777777777',role:'leo',kind:'tool',
  tool:'statistics',deps:[],parameters:{values:[2,4,6]},instruction:'',memory_ids:[],priority:0};
 if(dependent)model.deps=[prior.id];
 await call('create',{project_id:project,project_revision:1,project_sha256:'c'.repeat(64),goal:'Draft',priority:0,
  nodes:dependent?[prior,model,independent]:[model]});
 if(dependent){
  sql.prepare("UPDATE ai_workflow_runtime_nodes SET state='completed' WHERE owner_id=? AND workflow_id=? AND task_id=?")
   .run(owner,wid,prior.id);
  sql.prepare("INSERT INTO ai_request_ledger VALUES(?,?,?,?,?,2,'completed')")
   .run(owner,prior.request_id,'1'.repeat(64),'2'.repeat(64),now);
  sql.prepare("INSERT INTO ai_task_records(owner_id,request_id,role,prompt,draft) VALUES(?,?,'mia','Fixture','Fixture draft')")
   .run(owner,prior.request_id);
  const statsHash='8'.repeat(64);
  const stats=await call('prepare',{task_id:'stats',version:1,input_sha256:statsHash});
  await call('background_grant',{task_id:'stats',version:stats.version,input_sha256:statsHash,job_version:1,
   protocol:'office.harness-background.v1',free:true,consent:true},now+1);
 }
 const payload={role:'mia',mode:'task',task:'Use exact approved text.',free:true,consent:true,save_history:true,
  vault_owner:owner,vault_revision:1,primary:model.route.primary,auto:false,fallback:null};
 const preview={schema:'office.harness.v1',workflow_id:wid,task_id:'draft',request_id:model.request_id,agent_id:'mia',
  kind:'model',tool:null,parameters:{},project_revision:1,context:{goal:'Draft',agent_id:'mia',selected_memory:[],
   project:{id:project,revision:1},dependencies:[]},payload,
  background_model_policy:{schema:'office.harness-background-model.v1',harness_assisted:false,max_output_tokens:4096,
   system_prompt_utf8_bytes:100,reserved_tokens:5000,system_prompt_sha256:'d'.repeat(64),policy_sha256:'e'.repeat(64)},
  background_model_account_fingerprint:await sha256(spaced(payload)),background_model_citations:{mode:'none',ids:[]}};
 const consent=compact([owner,preview]),hash=await sha256(consent);
 const {version}=await call('prepare',{task_id:'draft',version:1,input_sha256:hash});
 const candidate={workflow_id:wid,task_id:'draft',version,input_sha256:hash};
 const approve=()=>call('background_grant',{...candidate,job_version:1,protocol:'office.harness-background.v1',
  free:true,consent:true,model_consent_json:consent});
 const scope=(operation,data={},at=now,who=owner)=>backgroundScope(db,env,{action:'harness_background_scope',
  owner_id:who,candidate,operation,data},at,row=>row);
 return {sql,db,env,call,model,payload,preview,consent,candidate,approve,scope};
}

test('model background remains off by default and requires exact stored owner/payload/route consent',async()=>{
 const f=await setup();
 delete f.env.OFFICE_HARNESS_BACKGROUND_MODELS_ENABLED;
 await assert.rejects(f.approve(),{status:409});
 f.env.OFFICE_HARNESS_BACKGROUND_MODELS_ENABLED='1';
 const wrong={...f.candidate,job_version:1,protocol:'office.harness-background.v1',free:true,consent:true,
  model_consent_json:f.consent.replace('exact approved','changed approved')};
 await assert.rejects(f.call('background_grant',wrong),{status:409});
 assert.equal(f.sql.prepare('SELECT COUNT(*) AS n FROM ai_workflow_background_model_payloads').get().n,0);
 assert.equal((await f.approve()).newly_recorded,true);
 assert.equal((await f.approve()).newly_recorded,false);
 assert.equal(f.sql.prepare('SELECT COUNT(*) AS n FROM ai_workflow_background_model_payloads').get().n,1);
 const read=await f.scope('ai_workflow_runtime_background_payload',{workflow_id:wid,task_id:'draft'});
 assert.deepEqual(read,{model:true,preview:f.preview});
 await assert.rejects(f.scope('ai_vault_credentials',{role:'mia'}),{status:409});
 await assert.rejects(f.scope('get',{id:project}),{status:409});
 await assert.rejects(f.scope('status',{},now,other),{status:403});
 assert.equal((await f.call('background_candidates')).candidates.length,1);
 await assert.rejects(f.call('prepare',{task_id:'draft',version:f.candidate.version,input_sha256:'f'.repeat(64)}),{status:409});
 f.sql.close();
});

test('optional pilot scope refuses other provider routes before granting a model',async()=>{
 const f=await setup();
 try{
  f.env.OFFICE_AI_PROVIDER_QUOTA_PILOT_SCOPE='["Groq","fixture"]';
  assert.equal(providerLimits(f.env,'Groq','fixture',now).rpm,2);
  assert.throws(()=>providerLimits(f.env,'Groq','different',now),{status:409});
  f.env.OFFICE_AI_PROVIDER_QUOTA_PILOT_SCOPE='["Groq","different"]';
  await assert.rejects(f.approve(),{status:409});
  f.env.OFFICE_AI_PROVIDER_QUOTA_PILOT_SCOPE='{"provider":"Groq","model":"fixture"}';
  await assert.rejects(f.approve(),{status:503});
  assert.equal(f.sql.prepare('SELECT COUNT(*) AS n FROM ai_workflow_background_grants').get().n,0);
 }finally{f.sql.close();}
});

test('vault revision and missing quota fence model discovery and atomic claim',async()=>{
 const f=await setup();await f.approve();
 f.sql.prepare('UPDATE ai_role_vault SET revision=2 WHERE owner_id=?').run(owner);
 assert.equal((await f.call('background_candidates')).candidates.length,0);
 assert.equal((await f.call('background_claim',{...f.candidate,lease:'f'.repeat(64),phase:'writing'})).granted,false);
 assert.equal((await f.call('get')).workflow.nodes[0].attempts,0);
 f.sql.close();
 const g=await setup();delete g.env.OFFICE_AI_PROVIDER_LIMITS;
 await assert.rejects(g.approve(),{status:503});
 assert.equal(g.sql.prepare('SELECT COUNT(*) AS n FROM ai_workflow_background_grants').get().n,0);
 g.sql.close();
});

test('a held model dependency cannot fill the only wake slot ahead of independent work',async()=>{
 const f=await setup({dependent:true});
 try{
  await f.approve();
  const candidates=async()=> (await f.call('background_candidates',{},now+1)).candidates.map(c=>c.task_id);
  assert.deepEqual(await candidates(),['draft']);
  const review=f.sql.prepare(`INSERT INTO ai_task_reviews VALUES(?,?,?,?,?)
   ON CONFLICT(owner_id,request_id) DO UPDATE SET decision=excluded.decision`);
  for(const decision of ['rejected','revision_requested','approved']){
   review.run(owner,'66666666-6666-6666-6666-666666666666','9'.repeat(64),decision,now+1);
   assert.deepEqual(await candidates(),[decision==='approved'?'draft':'stats'],decision);
   if(decision!=='approved'){
    assert.equal((await f.call('background_claim',{...f.candidate,lease:'f'.repeat(64),phase:'writing'},now+1)).granted,false);
   }
  }
  f.sql.prepare("UPDATE ai_workflow_runtime_nodes SET state='retryable_error' WHERE owner_id=? AND workflow_id=? AND task_id='prior'")
   .run(owner,wid);
  assert.deepEqual(await candidates(),['stats']);
  assert.equal(f.sql.prepare("SELECT SUM(attempts) AS n FROM ai_workflow_runtime_nodes").get().n,0);
 }finally{f.sql.close();}
});

test('model scope grants only exact ledger/provider operations and preserves a late cancelled checkpoint',async()=>{
 const f=await setup();await f.approve();
 const runtimeLease='f'.repeat(64);
 assert.equal((await f.scope('ai_workflow_runtime_background_claim',{...f.candidate,lease:runtimeLease,phase:'writing'})).granted,true);
 const vault=await f.scope('ai_vault_credentials',{role:'mia'});
 assert.equal(vault.primary.api_key,'fixture-key-do-not-send');assert.equal(vault.fallback,null);
 await assert.rejects(f.scope('ai_vault_credentials',{role:'atlas'}),{status:409});
 const args={request_id:f.model.request_id,fingerprint:f.preview.background_model_account_fingerprint,
  lease:'a'.repeat(64),workflow_id:wid,role:'mia',prompt:f.payload.task};
 await assert.rejects(f.scope('ai_task_reserve',{...args,prompt:'unapproved'}),{status:409});
 assert.equal((await f.scope('ai_task_reserve',args)).granted,true);
 assert.equal((await f.scope('ai_task_reserve',args)).granted,false);
 const admission={request_id:args.request_id,fingerprint:args.fingerprint,lease:args.lease,mode:'task',provider:'Groq',
  model:'fixture',role:'mia',vault_revision:1,connection:'vault-mia-primary',reserved_tokens:5000,
  system_prompt_utf8_bytes:100,max_output_tokens:4096};
 assert.equal((await f.scope('ai_provider_reserve',admission)).granted,true);
 assert.equal((await f.scope('ai_provider_reserve',admission)).granted,false);
 assert.equal((await f.scope('ai_workflow_runtime_gate',{workflow_id:wid,request_id:args.request_id})).allowed,true);
 await f.call('control',{command:'cancel',version:1});
 await assert.rejects(f.scope('ai_vault_credentials',{role:'mia'}),{status:409});
 assert.equal((await f.scope('ai_task_finish',{request_id:args.request_id,fingerprint:args.fingerprint,lease:args.lease,
  status:'completed',draft:'Saved once.',provider:'Groq',model:'fixture'})).status,'completed');
 const finish={workflow_id:wid,task_id:'draft',lease:runtimeLease,state:'completed',error_code:null,
  result:{schema:'office.harness-result.v1',text:'Saved once.',provider_outcome:'completed'}};
 assert.equal((await f.scope('ai_workflow_runtime_finish',finish)).state,'cancelled');
 await assert.rejects(f.scope('ai_workflow_runtime_finish',finish),{status:409});
 const node=(await f.call('get')).workflow.nodes[0];assert.equal(node.state,'cancelled');assert.equal(node.attempts,1);
 assert.equal(f.sql.prepare('SELECT COUNT(*) AS n FROM ai_provider_admissions').get().n,1);
 f.sql.close();
});

test('paused or cancelled background model holds its owner slot until checkpoint or lease expiry',async()=>{
 for(const [command,release] of [['pause','checkpoint'],['cancel','expiry']]){
  const f=await setup();
  try{
   await f.approve();
   const lease='f'.repeat(64);
   assert.equal((await f.scope('ai_workflow_runtime_background_claim',{...f.candidate,lease,phase:'writing'})).granted,true);
   await f.call('control',{command,version:1},now+1);
   const statsWorkflow='88888888-8888-8888-8888-888888888888';
   const call=(action,extra,at)=>f.call(action,{workflow_id:statsWorkflow,...extra},at);
   const nodes=['first','second'].map((id,i)=>({id,request_id:`99999999-9999-9999-9999-99999999999${i}`,
    role:'leo',kind:'tool',tool:'statistics',deps:[],parameters:{values:[2,4,6]},
    instruction:'',memory_ids:[],priority:0}));
   await call('create',{project_id:project,project_revision:1,project_sha256:'c'.repeat(64),
    goal:'Other workflow',priority:0,nodes},now+2);
   const pending=[];
   for(const node of nodes){
    const input_sha256='7'.repeat(64);
    const {version}=await call('prepare',{task_id:node.id,version:1,input_sha256},now+2);
    pending.push({task_id:node.id,version,input_sha256,phase:'computing',lease:'9'.repeat(64)});
   }
   const first=await Promise.all(pending.map(p=>call('claim',p,now+2)));
   assert.equal(first.filter(r=>r.granted).length,1,command);
   const held=pending[first.findIndex(r=>!r.granted)];
   assert.equal(f.sql.prepare('SELECT attempts FROM ai_workflow_runtime_nodes WHERE workflow_id=? AND task_id=?')
    .get(statsWorkflow,held.task_id).attempts,0);
   if(release==='checkpoint'){
    const r=await f.scope('ai_workflow_runtime_finish',{workflow_id:wid,task_id:'draft',lease,state:'completed',
     error_code:null,result:{schema:'office.harness-result.v1',text:'Fixture draft',provider_outcome:'completed'}},now+3);
    assert.equal(r.state,'paused');
   }
   assert.equal((await call('claim',held,release==='checkpoint'?now+3:now+240)).granted,true,release);
   assert.equal(f.sql.prepare('SELECT attempts FROM ai_workflow_runtime_nodes WHERE workflow_id=?').get(wid).attempts,1);
   assert.equal(f.sql.prepare('SELECT COUNT(*) AS n FROM ai_provider_admissions').get().n,0);
  }finally{f.sql.close();}
 }
});

test('unknown background model results never acquire another request or admission after lease expiry',async()=>{
 const f=await setup();await f.approve();
 assert.equal((await f.scope('ai_workflow_runtime_background_claim',{...f.candidate,lease:'f'.repeat(64),phase:'writing'})).granted,true);
 const after=(await f.call('get',{},now+241)).workflow.nodes[0];
 assert.equal(after.state,'retryable_error');assert.equal(after.error_code,'outcome_unknown');
 await assert.rejects(f.call('retry',{task_id:'draft',version:after.version},now+242),{status:409});
 await assert.rejects(f.scope('status',{},now+242),{status:409});
 await assert.rejects(f.scope('ai_workflow_runtime_background_claim',{...f.candidate,lease:'e'.repeat(64),phase:'writing'},now+242),{status:409});
 assert.deepEqual((await f.call('background_candidates',{},now+242)).candidates,[]);
 f.sql.close();
});

test('shared admission atomically enforces each of RPM TPM RPD TPD without refunding unknown work',async()=>{
 for(const axis of ['rpm','tpm','rpd','tpd']){
  const f=await setup();
  const policy={provider:'Groq',model:'fixture',rpm:10,tpm:100000,rpd:20,tpd:1000000,approved_until:now+86400,free_confirmed:true};
  policy[axis]=axis==='rpm'||axis==='rpd'?1:6000;
  f.env.OFFICE_AI_PROVIDER_LIMITS=JSON.stringify([policy]);
  const reserve=async at=>{
   const id=crypto.randomUUID(),fingerprint='1'.repeat(64),lease='2'.repeat(64);
   f.sql.prepare("INSERT INTO ai_request_ledger VALUES(?,?,?,?,?,2,'reserved')").run(owner,id,fingerprint,lease,at);
   f.sql.prepare("INSERT INTO ai_task_records(owner_id,request_id,role,prompt) VALUES(?,?,'mia','Exact prompt.')").run(owner,id);
   return providerAdmission(f.db,f.env,owner,{request_id:id,fingerprint,lease,provider:'Groq',model:'fixture',role:'mia',
    vault_revision:1,connection:'vault-mia-primary',mode:'task',reserved_tokens:5000,system_prompt_utf8_bytes:100,max_output_tokens:4096},at);
  };
  assert.equal((await reserve(now)).granted,true,axis);
  f.sql.prepare("UPDATE ai_request_ledger SET status='review'").run();
  assert.equal((await reserve(now+(axis==='rpd'||axis==='tpd'?61:0))).granted,false,axis);
  assert.equal(f.sql.prepare('SELECT COUNT(*) AS n FROM ai_provider_admissions').get().n,1,axis);
  f.sql.close();
 }
});

test('shared provider admission combines roles, rejects forged budgets and expires fail closed',async()=>{
 const f=await setup();
 await vaultAction(f.db,f.env,owner,{action:'ai_vault_save',role:'hugo',revision:0,auto:false,free_confirmed:true,
  primary:{provider:'Groq',model:'fixture',api_key:'different-fixture-credential'},fallback:null},now);
 const budget={request_id:crypto.randomUUID(),fingerprint:'1'.repeat(64),lease:'2'.repeat(64),provider:'Groq',model:'fixture',role:'mia',
  vault_revision:1,connection:'vault-mia-primary',mode:'task',reserved_tokens:5000,system_prompt_utf8_bytes:100,max_output_tokens:4096};
 const saved=spec=>{
  f.sql.prepare("INSERT INTO ai_request_ledger VALUES(?,?,?,?,?,2,'reserved')").run(owner,spec.request_id,spec.fingerprint,spec.lease,now);
  f.sql.prepare('INSERT INTO ai_task_records(owner_id,request_id,role,prompt) VALUES(?,?,?,?)').run(owner,spec.request_id,spec.role,'Exact prompt.');
 };
 saved(budget);
 await assert.rejects(providerAdmission(f.db,f.env,owner,{...budget,reserved_tokens:12},now),{status:409});
 await assert.rejects(providerAdmission(f.db,f.env,owner,{...budget,vault_revision:2},now),{status:409});
 await assert.rejects(providerAdmission(f.db,f.env,other,budget,now),{status:409});
 assert.equal((await providerAdmission(f.db,f.env,owner,budget,now)).granted,true);
 assert.equal((await providerAdmission(f.db,f.env,owner,budget,now)).granted,false);
 const second={...budget,request_id:crypto.randomUUID(),role:'hugo',connection:'vault-hugo-primary'};saved(second);
 assert.equal((await providerAdmission(f.db,f.env,owner,second,now)).granted,true);
 const third={...budget,request_id:crypto.randomUUID()};saved(third);
 assert.equal((await providerAdmission(f.db,f.env,owner,third,now)).granted,false);
 assert.equal((await providerAdmission(f.db,f.env,owner,third,now+61)).granted,true);
 await assert.rejects(providerAdmission(f.db,f.env,owner,{...third,request_id:crypto.randomUUID()},now+86400),{status:503});
 delete f.env.OFFICE_AI_PROVIDER_LIMITS;
 await assert.rejects(providerAdmission(f.db,f.env,owner,third,now),{status:503});
 f.sql.close();
});
