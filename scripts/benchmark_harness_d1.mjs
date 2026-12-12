// Synthetic SQLite benchmark: not D1 network latency, provider latency, or production load.
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {DatabaseSync} from 'node:sqlite';
import {runtimeAction as candidate} from '../backend/cloudflare/workflow-runtime.mjs';

if(process.argv.length!==3)throw Error('Usage: node scripts/benchmark_harness_d1.mjs BASELINE_WORKER_PATH');
const {runtimeAction:baseline}=await import(pathToFileURL(process.argv[2]));
const migrations=['schema.sql','migration-ai-ledger.sql','migration-ai-tasks.sql','migration-ai-reviews.sql','migration-ai-workflows.sql','migration-workflow-runtime.sql'].map(file=>readFileSync(new URL('../backend/cloudflare/'+file,import.meta.url),'utf8'));
const owner='11111111-1111-1111-1111-111111111111',other='22222222-2222-2222-2222-222222222222',project='33333333-3333-3333-3333-333333333333',workflow='44444444-4444-4444-4444-444444444444',now=1796860000;
const key='a'.repeat(64),settings={OFFICE_HARNESS_ENABLED:'1'};
function fixture(runtime){
 const sql=new DatabaseSync(':memory:');sql.exec('PRAGMA foreign_keys=ON');for(const m of migrations)sql.exec(m);
 for(const id of [owner,other])sql.prepare('INSERT INTO users(id,email,password_hash) VALUES(?,?,?)').run(id,'synthetic-'+id+'@invalid','unused');
 sql.prepare("INSERT INTO projects(id,owner_id,payload) VALUES(?,?,'{}')").run(project,owner);
 const meter={calls:0,transfer:0,trace:[]};
 const callSql=(s,p,mode)=>{
  const st=sql.prepare(s),result=mode==='all'?{results:st.all(...p)}:mode==='first'?st.get(...p)||null:st.run(...p);
  meter.transfer+=Buffer.byteLength(JSON.stringify(result));
  meter.trace.push([s,p]);return result;
 };
 const db={prepare(s){return {bind(...p){return {s,p,...Object.fromEntries(['first','all','run'].map(mode=>[mode,async()=>{meter.calls++;return callSql(s,p,mode)}]))}}}},
  async batch(stmts){meter.calls++;sql.exec('BEGIN');try{const result=stmts.map(({s,p})=>callSql(s,p,'all'));sql.exec('COMMIT');return result}catch(e){sql.exec('ROLLBACK');throw e}}};
 const call=(action,data={},at=now,who=owner)=>runtime(db,settings,who,{action:'ai_workflow_runtime_'+action,workflow_id:workflow,...data},at);
 const nodes=Array.from({length:24},(_,i)=>({
  id:'task-'+String(i).padStart(2,'0'),request_id:i.toString(16).padStart(8,'0')+'-1111-1111-1111-111111111111',
  deps:[],instruction:'synthetic',memory_ids:[],priority:0,
  ...(i===0?{role:'mia',kind:'model',tool:null,parameters:{},route:{revision:1,auto:false,primary:{provider:'Groq',model:'fixture',connection:'vault-mia-primary'},fallback:null}}:{role:'leo',kind:'tool',tool:'statistics',parameters:{values:[1,2,3]}}),
 }));
 const measure=async(action,at=now)=>{
  meter.calls=0;meter.transfer=0;meter.trace.length=0;
  const t0=performance.now(),response=await call(action,{},at),ms=performance.now()-t0;
  return {response,ms,calls:meter.calls,returned_db_json_bytes:meter.transfer};
 };
 async function seed(){
  await call('create',{project_id:project,project_revision:1,project_sha256:key,goal:'Synthetic benchmark',nodes,priority:0});
  // Representative large saved body, not real data or provider output.
  const large={schema:'office.harness-result.v1',text:'x'.repeat(48000),diagnostic:{usage:{prompt_tokens:226,completion_tokens:17,total_tokens:243}}};
  const update=sql.prepare('UPDATE ai_workflow_runtime_nodes SET state=?,result_json=? WHERE task_id=?');
  for(let i=2;i<nodes.length;i++)update.run('completed',JSON.stringify(large),nodes[i].id);
 }
 async function recovery(){
  for(const n of nodes.slice(0,2)){
   const p=await call('prepare',{task_id:n.id,version:1,input_sha256:key});
   assert.equal((await call('claim',{task_id:n.id,version:p.version,input_sha256:key,lease:key,phase:'computing'})).granted,true);
  }
  const n=nodes[0];
  sql.prepare("INSERT INTO ai_request_ledger VALUES(?,?,?,?,?,2,'completed')").run(owner,n.request_id,key,key,now);
  sql.prepare("INSERT INTO ai_task_records(owner_id,request_id,role,prompt,draft,provider,model) VALUES(?,?,?,'synthetic','saved draft','Groq','fixture')").run(owner,n.request_id,n.role);
 }
 const overviewPlan=()=>{
  const [s,p]=meter.trace.at(-1);
  return sql.prepare('EXPLAIN QUERY PLAN '+s).all(...p).map(row=>row.detail);
 };
 return {sql,call,seed,recovery,measure,overviewPlan};
}
const measureMany=async(runtime)=>{
 const summaries=[];
 for(const [label,action] of [['overview','overview'],['steady_workflow','get'],['recover_two_nodes','get']]){
  const rs=[];let query_plan;
  for(let i=0;i<34;i++){
   const f=fixture(runtime);
   await f.seed();
   if(label==='recover_two_nodes')await f.recovery();
   const r=await f.measure(action,label==='recover_two_nodes'?now+241:now);
   if(label==='overview')query_plan=f.overviewPlan();
   if(i>=4)rs.push(r);
   f.sql.close();
  }
  const ms=rs.map(x=>x.ms).sort((a,b)=>a-b), pct=q=>+(ms[Math.ceil(q*ms.length)-1].toFixed(3));
  const first=rs[0],stats={fixture:label,passes:rs.length,p50_local_ms:pct(.5),p95_local_ms:pct(.95),calls:first.calls,db_json_bytes:first.returned_db_json_bytes};
  assert.ok(rs.every(r=>r.calls===first.calls&&r.returned_db_json_bytes===first.returned_db_json_bytes));
  summaries.push({stats,res:first.response,query_plan});
 }
 return summaries;
};
const before=await measureMany(baseline),after=await measureMany(candidate);
assert.deepEqual(before.map(c=>c.res),after.map(c=>c.res),'Model, usage, recovered work and visible payloads must be equivalent');
assert.deepEqual(after[2].res.workflow.nodes.slice(0,2).map(n=>[n.state,n.result?.recovered??false,n.error_code]),[['completed',true,null],['retryable_error',false,'outcome_unknown']]);
assert.equal(after[0].res.tasks.find(x=>x.task_id==='task-00').model,'fixture');
console.log(JSON.stringify({baseline:before.map(r=>r.stats),candidate:after.map(r=>r.stats),overview_query_plan:after[0].query_plan},null,2));
