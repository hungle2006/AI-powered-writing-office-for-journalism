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
 if(migration)sql.exec(readFileSync(new URL('./migration-ai-tasks.sql',import.meta.url),'utf8'));
 return {sql,prepare(s){return {bind(...args){return {async first(){return sql.prepare(s).get(...args)||null},async all(){return {results:sql.prepare(s).all(...args)}}}}}},async batch(stmts){sql.exec('BEGIN');try{const results=[];for(const stmt of stmts)results.push(await stmt.all());sql.exec('COMMIT');return results}catch(e){sql.exec('ROLLBACK');throw e}}};
}
test('saved task reserves quota and stores draft with owner scope',async()=>{const db=setup();assert.equal((await aiQuota(db,owner,reserve,now)).granted,true);assert.equal((await aiQuota(db,owner,{...reserve,lease:'c'.repeat(64)},now)).granted,false);assert.equal((await aiQuota(db,other,{action:'ai_task_get',request_id:req.request_id},now)).task,null);assert.equal((await aiQuota(db,owner,finish,now+1)).status,'completed');const detail=(await aiQuota(db,owner,{action:'ai_task_get',request_id:req.request_id},now)).task;assert.equal(detail.draft,'test draft');assert.equal(detail.prompt,'test prompt');assert.equal(detail.status,'completed');assert.ok(!('lease' in detail));assert.equal((await aiQuota(db,other,{action:'ai_task_list'},now)).tasks.length,0);assert.equal((await aiQuota(db,owner,{action:'ai_task_list'},now)).tasks.length,1);await assert.rejects(aiQuota(db,owner,finish,now+2),{status:409})});
test('missing migration rolls back quota; no reservation survives',async()=>{const db=setup(false);await assert.rejects(aiQuota(db,owner,reserve,now));assert.equal(db.sql.prepare('SELECT count(*) AS n FROM ai_request_ledger').get().n,0)});
test('wrong lease cannot persist a draft and review stores no partial output',async()=>{const db=setup();await aiQuota(db,owner,reserve,now);await assert.rejects(aiQuota(db,owner,{...finish,lease:'c'.repeat(64)},now),{status:409});await aiQuota(db,owner,{...finish,status:'review'},now);const t=(await aiQuota(db,owner,{action:'ai_task_get',request_id:req.request_id},now)).task;assert.equal(t.draft,null);assert.equal(t.status,'review')});
