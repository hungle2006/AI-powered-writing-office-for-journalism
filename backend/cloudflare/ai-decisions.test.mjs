import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {decisionAction} from './ai-decisions.mjs';
const owner='11111111-1111-1111-1111-111111111111',other='22222222-2222-2222-2222-222222222222',request_id='33333333-3333-3333-3333-333333333333';
const env={OFFICE_DECISIONS_ENABLED:'1'},now=1796807000;
function fixture(){const sql=new DatabaseSync(':memory:');sql.exec(readFileSync(new URL('./schema.sql',import.meta.url),'utf8'));sql.exec(readFileSync(new URL('./migration-ai-ledger.sql',import.meta.url),'utf8'));sql.exec(readFileSync(new URL('./migration-ai-decisions.sql',import.meta.url),'utf8'));for(const id of [owner,other])sql.prepare('INSERT INTO users(id,email,password_hash) VALUES(?,?,?)').run(id,id+'@invalid','unused');return {sql,db:{prepare(s){return {bind(...p){return {first:async()=>sql.prepare(s).get(...p)||null,all:async()=>({results:sql.prepare(s).all(...p)}),run:async()=>sql.prepare(s).run(...p)}}}}}}}
const args={request_id,project_id:'',fingerprint:'a'.repeat(64),schema_version:'office.p11.v2'};
const result={protocol:'office.p11.v2',intent:{primary:'translation'},needsReview:false};
test('metadata snapshots are owner-scoped, fenced, immutable and cache-scoped',async()=>{
 const {db,sql}=fixture();try{
 assert.equal((await decisionAction(db,env,owner,{action:'ai_decision_reserve',...args},now)).granted,true);
 assert.equal((await decisionAction(db,env,owner,{action:'ai_decision_reserve',...args},now)).granted,false);
 assert.equal((await decisionAction(db,env,other,{action:'ai_decision_get',request_id},now)).decision,null);
 await assert.rejects(decisionAction(db,env,owner,{action:'ai_decision_finish',...args,fingerprint:'b'.repeat(64),state:'ready',result},now),{status:409});
 assert.equal((await decisionAction(db,env,owner,{action:'ai_decision_finish',...args,state:'ready',result},now)).recorded,true);
 assert.equal((await decisionAction(db,env,owner,{action:'ai_decision_cache',...args},now+10)).decision.result.intent.primary,'translation');
 assert.equal((await decisionAction(db,env,other,{action:'ai_decision_cache',...args},now+10)).decision,null);
 assert.equal((await decisionAction(db,env,owner,{action:'ai_decision_cache',...args,fingerprint:'b'.repeat(64)},now+10)).decision,null);
 assert.equal((await decisionAction(db,env,owner,{action:'ai_decision_cache',...args},now+61)).decision,null);
 await assert.rejects(decisionAction(db,env,owner,{action:'ai_decision_finish',...args,state:'ready',result},now),{status:409});
 assert.equal((await decisionAction(db,env,owner,{action:'ai_decision_get',request_id},now+7*86400)).decision,null);
 }finally{sql.close()}
});
test('disabled storage, invalid project, cross-content reuse and arbitrary fields rejected',async()=>{
 const {db,sql}=fixture();try{
 await assert.rejects(decisionAction(db,{},owner,{action:'ai_decision_list'},now),{status:503});
 await assert.rejects(decisionAction(db,env,owner,{action:'ai_decision_reserve',...args,project_id:other},now),{status:404});
 await decisionAction(db,env,owner,{action:'ai_decision_reserve',...args},now);
 await assert.rejects(decisionAction(db,env,owner,{action:'ai_decision_reserve',...args,fingerprint:'b'.repeat(64)},now),{status:409});
 await assert.rejects(decisionAction(db,env,owner,{action:'ai_decision_finish',...args,state:'ready',result:{...result,api_key:'should-not-store'}},now),{status:400});
 await decisionAction(db,env,other,{action:'ai_decision_delete',request_id},now);
 assert.equal((await decisionAction(db,env,owner,{action:'ai_decision_list'},now)).decisions.length,1);
 await decisionAction(db,env,owner,{action:'ai_decision_delete',request_id},now);
 assert.equal((await decisionAction(db,env,owner,{action:'ai_decision_list'},now)).decisions.length,0);
 }finally{sql.close()}
});

test('a single task binds only matching goal, role, route and revision',async()=>{
 const {db,sql}=fixture();try{
 const task='66666666-6666-6666-6666-666666666666',goal_hash='c'.repeat(64),primary={provider:'Groq',model:'fixture',connection:'vault-emma-primary'};
 const snapshot={protocol:'office.p11.v2',audit:{goalHash:goal_hash},plan:{steps:[{role:'emma',route:{primary,revision:1}}]}};
 await decisionAction(db,env,owner,{action:'ai_decision_reserve',...args},now);
 await decisionAction(db,env,owner,{action:'ai_decision_finish',...args,state:'ready',result:snapshot},now);
 sql.prepare("INSERT INTO ai_request_ledger(owner_id,request_id,fingerprint,lease,created_at,reserved,status) VALUES(?,?,?,?,?,2,'reserved')").run(owner,task,'a'.repeat(64),'b'.repeat(64),now);
 const link={action:'ai_decision_bind_task',request_id,task_request_id:task,goal_hash,role:'emma',primary,revision:1};
 await assert.rejects(decisionAction(db,env,owner,{...link,goal_hash:'d'.repeat(64)},now),{status:409});
 await assert.rejects(decisionAction(db,env,owner,{...link,role:'mia'},now),{status:409});
 await assert.rejects(decisionAction(db,env,owner,{...link,revision:2},now),{status:409});
 await assert.rejects(decisionAction(db,env,other,link,now),{status:404});
 const second='77777777-7777-7777-7777-777777777777';
 sql.prepare("INSERT INTO ai_request_ledger(owner_id,request_id,fingerprint,lease,created_at,reserved,status) VALUES(?,?,?,?,?,2,'reserved')").run(owner,second,'a'.repeat(64),'b'.repeat(64),now);
 const competing=await Promise.allSettled([decisionAction(db,env,owner,link,now),decisionAction(db,env,owner,{...link,task_request_id:second},now)]);
 assert.equal(competing.filter(x=>x.status==='fulfilled').length,1);
 assert.equal(competing.find(x=>x.status==='rejected').reason.status,409);
 assert.equal((await decisionAction(db,env,owner,link,now)).bound,true);
 const saved=(await decisionAction(db,env,owner,{action:'ai_decision_get',request_id},now)).decision;
 assert.equal(saved.result.audit.taskRequestId,task);
 }finally{sql.close()}
});
