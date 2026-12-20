import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {runtimeAction} from './workflow-runtime.mjs';
const owner='11111111-1111-1111-1111-111111111111',pid='33333333-3333-3333-3333-333333333333',wid='44444444-4444-4444-4444-444444444444',now=1796860000;
const env={OFFICE_HARNESS_ENABLED:'1',OFFICE_AI_WORKFLOW_ENABLED:'1',OFFICE_AI_TASK_QUOTA_UNLIMITED:'1'};
function setup(){
 const sql=new DatabaseSync(':memory:');sql.exec('PRAGMA foreign_keys=ON');
 for(const f of ['schema.sql','migration-ai-ledger.sql','migration-ai-tasks.sql','migration-ai-reviews.sql','migration-ai-workflows.sql','migration-workflow-runtime.sql','migration-workflow-background.sql'])sql.exec(readFileSync(new URL('./'+f,import.meta.url),'utf8'));
 sql.prepare('INSERT INTO users(id,email,password_hash) VALUES(?,?,?)').run(owner,owner+'@invalid','unused');
 sql.prepare("INSERT INTO projects(id,owner_id,payload) VALUES(?,?,'{}')").run(pid,owner);
 const db={prepare(s){return {bind(...p){return {first:async()=>sql.prepare(s).get(...p)||null,all:async()=>({results:sql.prepare(s).all(...p)}),run:async()=>sql.prepare(s).run(...p)}}}},async batch(stmts){sql.exec('BEGIN');try{const out=[];for(const stmt of stmts)out.push(await stmt.all());sql.exec('COMMIT');return out}catch(e){sql.exec('ROLLBACK');throw e}}};
 const call=(action,data={},at=now)=>runtimeAction(db,env,owner,{action:'ai_workflow_runtime_'+action,workflow_id:wid,...data},at);
 return {sql,call};
}
const node={id:'a',request_id:'aaaaaaaa-1111-1111-1111-111111111111',role:'leo',kind:'tool',tool:'statistics',deps:[],parameters:{values:[1,2,3]},instruction:'fixture',memory_ids:[],priority:0};
const create={project_id:pid,project_revision:1,project_sha256:'a'.repeat(64),goal:'Fixture task graph',nodes:[node],priority:0};
const lease='c'.repeat(64),failure={schema:'office.harness-result.v1',error:'fixture'};
async function claim(call){
 const n=(await call('get')).workflow.nodes[0];
 const p=await call('prepare',{task_id:'a',version:n.version,input_sha256:'b'.repeat(64)});
 assert.equal((await call('claim',{task_id:'a',version:p.version,input_sha256:'b'.repeat(64),lease,phase:'computing'})).granted,true);
}
test('pause/resume restores a settled offline failure and keeps its manual retry',async()=>{
 const {call,sql}=setup();await call('create',create);await claim(call);
 await call('finish',{task_id:'a',lease,state:'failed',error_code:'fixture',result:failure});
 await call('control',{command:'pause',version:1});await call('control',{command:'resume',version:2});
 const n=(await call('get')).workflow.nodes[0];
 assert.equal(n.state,'failed');assert.equal(n.error_code,'fixture');assert.deepEqual(n.result,failure);assert.equal(n.attempts,1);
 assert.equal((await call('retry',{task_id:'a',version:n.version})).reset,true);
 sql.close();
});
test('a manual offline failure recorded during pause resumes as its recorded outcome',async()=>{
 const {call,sql}=setup();await call('create',create);await claim(call);
 await call('control',{command:'pause',version:1});
 assert.equal((await call('finish',{task_id:'a',lease,state:'retryable_error',error_code:'fixture',result:failure})).state,'paused');
 await call('control',{command:'resume',version:2});
 const wf=(await call('get')).workflow;
 assert.equal(wf.nodes[0].state,'retryable_error');assert.equal(wf.state,'retryable_error');assert.equal(wf.nodes[0].attempts,1);
 sql.close();
});
test('an in-flight manual claim without a checkpoint stays held after resume; nothing is replayed',async()=>{
 const {call,sql}=setup();await call('create',create);await claim(call);
 await call('control',{command:'pause',version:1});await call('control',{command:'resume',version:2});
 const n=(await call('get')).workflow.nodes[0];
 assert.equal(n.state,'paused');assert.equal(n.attempts,1);assert.equal(n.result,null);
 await assert.rejects(call('prepare',{task_id:'a',version:n.version,input_sha256:'b'.repeat(64)}),{status:409});
 await assert.rejects(call('retry',{task_id:'a',version:n.version}),{status:409});
 sql.close();
});
test('a failed checkpoint carrying an algorithm result is never promoted to completed by resume',async()=>{
 for(const pauseFirst of [false,true]){
  const {call,sql}=setup();await call('create',create);await claim(call);
  // e.g. export budget exceeded after the algorithm itself completed (HTTP 413).
  const result={schema:'office.harness-result.v1',scientific:{mean:2},provider_outcome:'completed',error:'http_413'};
  if(pauseFirst)await call('control',{command:'pause',version:1});
  await call('finish',{task_id:'a',lease,state:'failed',error_code:'http_413',result});
  if(!pauseFirst)await call('control',{command:'pause',version:1});
  await call('control',{command:'resume',version:2});
  const n=(await call('get')).workflow.nodes[0];
  assert.equal(n.state,'failed');assert.equal(n.error_code,'http_413');
  sql.close();
 }
});
