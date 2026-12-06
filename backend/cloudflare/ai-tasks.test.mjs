import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {aiQuota} from './ai-quota.mjs';
const owner='11111111-1111-1111-1111-111111111111',other='22222222-2222-2222-2222-222222222222',now=1796300000;
const req={request_id:'aaaaaaaa-1111-1111-1111-111111111111',fingerprint:'a'.repeat(64),lease:'b'.repeat(64),role:'atlas',prompt:'test prompt'};
const reserve={...req,action:'ai_task_reserve'},finish={...req,action:'ai_task_finish',status:'completed',draft:'test draft',provider:'Groq',model:'fixture'};
function setup(migration=true){
 const sql=new DatabaseSync(':memory:');sql.exec('PRAGMA foreign_keys=ON');sql.exec(readFileSync(new URL('./migration-ai-ledger.sql',import.meta.url),'utf8'));
 if(migration){sql.exec(readFileSync(new URL('./migration-ai-tasks.sql',import.meta.url),'utf8'));sql.exec(readFileSync(new URL('./migration-ai-reviews.sql',import.meta.url),'utf8'))}
 return {sql,prepare(s){return {bind(...args){return {async first(){return sql.prepare(s).get(...args)||null},async all(){return {results:sql.prepare(s).all(...args)}}}}}},async batch(stmts){sql.exec('BEGIN');try{const results=[];for(const stmt of stmts)results.push(await stmt.all());sql.exec('COMMIT');return results}catch(e){sql.exec('ROLLBACK');throw e}}};
}
test('saved task reserves quota and stores draft with owner scope',async()=>{const db=setup();assert.equal((await aiQuota(db,owner,reserve,now)).granted,true);assert.equal((await aiQuota(db,owner,{...reserve,lease:'c'.repeat(64)},now)).granted,false);assert.equal((await aiQuota(db,other,{action:'ai_task_get',request_id:req.request_id},now)).task,null);assert.equal((await aiQuota(db,owner,finish,now+1)).status,'completed');const detail=(await aiQuota(db,owner,{action:'ai_task_get',request_id:req.request_id},now)).task;assert.equal(detail.draft,'test draft');assert.equal(detail.prompt,'test prompt');assert.equal(detail.status,'completed');assert.ok(!('lease' in detail));assert.equal((await aiQuota(db,other,{action:'ai_task_list'},now)).tasks.length,0);assert.equal((await aiQuota(db,owner,{action:'ai_task_list'},now)).tasks.length,1);await assert.rejects(aiQuota(db,owner,finish,now+2),{status:409})});
test('missing migration rolls back quota; no reservation survives',async()=>{const db=setup(false);await assert.rejects(aiQuota(db,owner,reserve,now));assert.equal(db.sql.prepare('SELECT count(*) AS n FROM ai_request_ledger').get().n,0)});
test('wrong lease cannot persist a draft and review without partial clears output',async()=>{const db=setup();await aiQuota(db,owner,reserve,now);await assert.rejects(aiQuota(db,owner,{...finish,lease:'c'.repeat(64)},now),{status:409});await aiQuota(db,owner,{...req,action:'ai_task_finish',status:'review'},now);const t=(await aiQuota(db,owner,{action:'ai_task_get',request_id:req.request_id},now)).task;assert.equal(t.draft,null);assert.equal(t.status,'review')});

test('human approval bound to saved draft and owner, idempotent but immutable',async()=>{const db=setup();await aiQuota(db,owner,reserve,now);await aiQuota(db,owner,finish,now+1);const {task}=await aiQuota(db,owner,{action:'ai_task_get',request_id:req.request_id},now);assert.match(task.review_sha256,/^[a-f0-9]{64}$/);const decision={action:'ai_task_decide',request_id:req.request_id,review_sha256:task.review_sha256,decision:'approved'};await assert.rejects(aiQuota(db,other,decision,now),{status:404});await assert.rejects(aiQuota(db,owner,{...decision,review_sha256:'0'.repeat(64)},now),{status:409});const first=await aiQuota(db,owner,decision,now+2);assert.equal(first.decision,'approved');assert.deepEqual(await aiQuota(db,owner,decision,now+5),first);await assert.rejects(aiQuota(db,owner,{...decision,decision:'rejected'},now),{status:409});assert.equal((await aiQuota(db,owner,{action:'ai_task_list'},now)).tasks[0].review_decision,'approved');assert.equal((await aiQuota(db,owner,{action:'ai_quota_status'},now)).own,2)});
test('unfinished draft cannot be approved; revision request records decision without inference',async()=>{const db=setup();await aiQuota(db,owner,reserve,now);const d={action:'ai_task_decide',request_id:req.request_id,review_sha256:'0'.repeat(64),decision:'revision_requested'};await assert.rejects(aiQuota(db,owner,d,now),{status:409});await aiQuota(db,owner,finish,now+1);const {task}=await aiQuota(db,owner,{action:'ai_task_get',request_id:req.request_id},now);assert.equal((await aiQuota(db,owner,{...d,review_sha256:task.review_sha256},now+2)).decision,'revision_requested');assert.equal((await aiQuota(db,owner,{action:'ai_quota_status'},now)).own,2)});

test('command overview counts all saved tasks, owner scoped, without prompt or draft',async()=>{const db=setup();await aiQuota(db,owner,reserve,now);await aiQuota(db,owner,finish,now+1);const {task}=await aiQuota(db,owner,{action:'ai_task_get',request_id:req.request_id},now);await aiQuota(db,owner,{action:'ai_task_decide',request_id:req.request_id,review_sha256:task.review_sha256,decision:'approved'},now+2);await aiQuota(db,other,reserve,now);const result=await aiQuota(db,owner,{action:'ai_task_overview'},now+3);assert.equal(result.totals.total,1);assert.equal(result.totals.approved,1);assert.equal(result.totals.waiting_approval,0);assert.equal(result.roles.length,12);assert.equal(result.roles.find(r=>r.role==='atlas').completed,1);assert.ok(!JSON.stringify(result).includes('test prompt'));assert.ok(!JSON.stringify(result).includes('test draft'));assert.equal((await aiQuota(db,other,{action:'ai_task_overview'},now+3)).totals.reserved,1)});
test('overview counts beyond recent history window and empty owner accurately',async()=>{const db=setup();for(let i=0;i<35;i++){const id='aaaaaaaa-1111-1111-1111-'+String(i).padStart(12,'0');db.sql.prepare("INSERT INTO ai_request_ledger(owner_id,request_id,fingerprint,lease,created_at,reserved,status) VALUES(?,?,?,?,?,2,'completed')").run(owner,id,req.fingerprint,req.lease,now-i);db.sql.prepare("INSERT INTO ai_task_records(owner_id,request_id,role,prompt,draft) VALUES(?,?,'mia','fixture','draft')").run(owner,id)}const r=await aiQuota(db,owner,{action:'ai_task_overview'},now);assert.equal(r.totals.waiting_approval,35);assert.equal(r.roles.find(x=>x.role==='mia').total,35);assert.equal((await aiQuota(db,owner,{action:'ai_task_list'},now)).tasks.length,30);assert.equal((await aiQuota(db,other,{action:'ai_task_overview'},now)).totals.total,0)});

test('checkpoint is owner and lease scoped; review partial survives reload but cannot be approved',async()=>{
 const db=setup();await aiQuota(db,owner,reserve,now);
 const cp={...req,action:'ai_task_checkpoint',draft:'first',provider:'Google Gemini',model:'fixture'};
 await assert.rejects(aiQuota(db,other,cp,now),{status:409});
 await assert.rejects(aiQuota(db,owner,{...cp,lease:'c'.repeat(64)},now),{status:409});
 await aiQuota(db,owner,cp,now);
 const active=(await aiQuota(db,owner,{action:'ai_task_get',request_id:req.request_id},now)).task;
 assert.equal(active.status,'reserved');assert.equal(active.draft,'first');assert.equal(active.review_sha256,undefined);
 await assert.rejects(aiQuota(db,owner,{...cp,draft:'changed'},now),{status:409});
 await aiQuota(db,owner,{...finish,status:'review',draft:'first second',provider:'Google Gemini',model:'fixture'},now+1);
 const final=(await aiQuota(db,owner,{action:'ai_task_get',request_id:req.request_id},now+2)).task;
 assert.equal(final.draft,'first second');assert.equal(final.status,'review');assert.equal(final.review_sha256,undefined);
 await assert.rejects(aiQuota(db,owner,{...req,action:'ai_task_decide',review_sha256:'0'.repeat(64),decision:'approved'},now+2),{status:409});
 await assert.rejects(aiQuota(db,owner,cp,now+2),{status:409});
});
test('blocked final clears earlier checkpoint',async()=>{
 const db=setup();await aiQuota(db,owner,reserve,now);
 await aiQuota(db,owner,{...req,action:'ai_task_checkpoint',draft:'first',provider:'Google Gemini',model:'fixture'},now);
 await aiQuota(db,owner,{...req,action:'ai_task_finish',status:'review'},now+1);
 assert.equal((await aiQuota(db,owner,{action:'ai_task_get',request_id:req.request_id},now+2)).task.draft,null);
});

test('unlimited mode supports saved tasks for all twelve roles and retains draft review',async()=>{
 const db=setup(),env={OFFICE_AI_TASK_QUOTA_UNLIMITED:'1'};
 const roles=['atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris'];
 for(let i=0;i<36;i++){
  const request_id=String(i+1).padStart(8,'0')+'-1111-1111-1111-111111111111',role=roles[i%12];
  assert.equal((await aiQuota(db,owner,{...reserve,request_id,role},now,env)).granted,true);
  assert.equal((await aiQuota(db,owner,{...finish,request_id},now+1,env)).status,'completed');
  const {task}=await aiQuota(db,owner,{action:'ai_task_get',request_id},now+2,env);
  assert.equal(task.role,role);assert.equal(task.status,'completed');assert.match(task.review_sha256,/^[a-f0-9]{64}$/);
  assert.equal((await aiQuota(db,other,{action:'ai_task_get',request_id},now+2,env)).task,null);
 }
 assert.equal(db.sql.prepare('SELECT COUNT(*) AS n FROM ai_task_records').get().n,36);
 assert.equal((await aiQuota(db,owner,{action:'ai_task_overview'},now+2,env)).totals.waiting_approval,36);
});
