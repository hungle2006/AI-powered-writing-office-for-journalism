import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {aiQuota,quotaPolicy} from './ai-quota.mjs';
const owner='11111111-1111-1111-1111-111111111111',other='22222222-2222-2222-2222-222222222222',now=1796300000;
const request=n=>String(n).padStart(8,'0')+'-1111-1111-1111-111111111111';
function setup(){
 const sql=new DatabaseSync(':memory:');sql.exec(readFileSync(new URL('./migration-ai-ledger.sql',import.meta.url),'utf8'));sql.exec(readFileSync(new URL('./migration-ai-connection-tests.sql',import.meta.url),'utf8'));sql.exec(readFileSync(new URL('./migration-ai-tasks.sql',import.meta.url),'utf8'));
 return {prepare(s){return {bind(...args){return {async first(){return sql.prepare(s).get(...args)||null}}}}}};
}
const data=(n,action='ai_quota_reserve')=>({action,request_id:request(n),fingerprint:'a'.repeat(64),lease:'b'.repeat(64)});
test('atomic reservation, duplicate, and owner isolation',async()=>{const db=setup();assert.equal((await aiQuota(db,owner,data(1),now)).granted,true);assert.equal((await aiQuota(db,owner,data(1),now)).granted,false);assert.equal((await aiQuota(db,other,data(1,'ai_quota_get'),now)).status,'unknown');await assert.rejects(aiQuota(db,owner,{...data(1),fingerprint:'c'.repeat(64)},now),{status:409})});
test('cap, no refund, and rolling window',async()=>{const db=setup();for(let i=1;i<=3;i++)assert.equal((await aiQuota(db,owner,data(i),now)).granted,true);assert.equal((await aiQuota(db,owner,data(4),now)).status,'quota_exhausted');await aiQuota(db,owner,{...data(1,'ai_quota_finish'),status:'failed'},now);assert.equal((await aiQuota(db,owner,data(4),now)).granted,false);assert.equal((await aiQuota(db,owner,data(4),now+86400)).granted,true)});
test('fenced completion and global cap',async()=>{const db=setup();for(let i=0;i<12;i++){const u=String(i+1).padStart(8,'0')+'-2222-2222-2222-222222222222';assert.equal((await aiQuota(db,u,data(1),now)).granted,true)}assert.equal((await aiQuota(db,owner,data(2),now)).granted,false);const u='00000001-2222-2222-2222-222222222222';await assert.rejects(aiQuota(db,u,{...data(1,'ai_quota_finish'),status:'completed',lease:'c'.repeat(64)},now),{status:409});assert.equal((await aiQuota(db,u,{...data(1,'ai_quota_finish'),status:'completed'},now)).status,'completed')});

test('configured bounded quota, rolling expiry, no reset and fail closed',async()=>{
 const db=setup(),env={OFFICE_AI_OWNER_ATTEMPTS_24H:'24',OFFICE_AI_TOTAL_ATTEMPTS_24H:'96'};
 assert.deepEqual(quotaPolicy(env),{ownCap:24,totalCap:96});
 for(let i=1;i<=12;i++)assert.equal((await aiQuota(db,owner,data(i),now+i,env)).granted,true);
 assert.equal((await aiQuota(db,owner,data(13),now+12,env)).granted,false);
 const status=await aiQuota(db,owner,{action:'ai_quota_status'},now+12,env);
 assert.equal(status.own,24);assert.equal(status.nextAvailableAt,now+1+86400);
 assert.equal((await aiQuota(db,owner,data(13),now+1+86400,env)).granted,true);
 await assert.rejects(aiQuota(db,owner,data(14),now+1+86400,{...env,OFFICE_AI_OWNER_ATTEMPTS_24H:'999'}),{status:503});
 assert.equal((await aiQuota(db,owner,data(1,'ai_quota_get'),now,{OFFICE_AI_OWNER_ATTEMPTS_24H:'bad'})).status,'reserved');
});
test('next available respects global capacity and same-second expiries',async()=>{
 const db=setup(),env={OFFICE_AI_OWNER_ATTEMPTS_24H:'6',OFFICE_AI_TOTAL_ATTEMPTS_24H:'24'};
 for(let i=0;i<12;i++){const u=String(i+1).padStart(8,'0')+'-2222-2222-2222-222222222222';await aiQuota(db,u,data(1),now+5,env)}
 const s=await aiQuota(db,owner,{action:'ai_quota_status'},now+6,env);
 assert.equal(s.nextAvailableAt,now+5+86400);
});

test('separate smoke tests do not spend task quota, no application rate cap and fencing',async()=>{
 const db=setup(),env={OFFICE_AI_TEST_QUOTA_ENABLED:'1'};
 for(let i=1;i<=3;i++)assert.equal((await aiQuota(db,owner,data(i),now,env)).granted,true);
 assert.equal((await aiQuota(db,owner,data(4),now,env)).status,'quota_exhausted');
 const before=await aiQuota(db,owner,{action:'ai_quota_status'},now,env);
 assert.deepEqual(await aiQuota(db,owner,{action:'ai_test_status'},now,env),{enabled:true,appRateLimited:false,countsTowardTaskQuota:false});
 assert.equal((await aiQuota(db,owner,data(100,'ai_test_reserve'),now,env)).granted,true);
 assert.equal((await aiQuota(db,owner,data(100,'ai_test_reserve'),now,env)).granted,false);
 await assert.rejects(aiQuota(db,owner,data(100),now,env),{status:409});
 await assert.rejects(aiQuota(db,owner,data(1,'ai_test_reserve'),now,env),{status:409});
 assert.equal((await aiQuota(db,owner,data(101,'ai_test_reserve'),now,env)).granted,true);
 assert.equal((await aiQuota(db,owner,data(102,'ai_test_reserve'),now,env)).granted,true);
 await assert.rejects(aiQuota(db,owner,{...data(100,'ai_test_finish'),lease:'c'.repeat(64),status:'completed'},now,env),{status:409});
 assert.equal((await aiQuota(db,owner,{...data(100,'ai_test_finish'),status:'completed'},now,env)).status,'completed');
 assert.equal((await aiQuota(db,owner,data(100,'ai_quota_get'),now,env)).status,'completed');
 assert.equal((await aiQuota(db,other,data(100,'ai_quota_get'),now,env)).status,'unknown');
 for(let i=0;i<100;i++)assert.equal((await aiQuota(db,owner,data(200+i,'ai_test_reserve'),now,env)).granted,true);
 for(let i=0;i<20;i++)assert.equal((await aiQuota(db,other,data(400+i,'ai_test_reserve'),now,env)).granted,true);
 assert.deepEqual(await aiQuota(db,owner,{action:'ai_quota_status'},now,env),before);
 await assert.rejects(aiQuota(db,owner,data(500,'ai_test_reserve'),now,{}),{status:503});
});

test('unlimited tasks accept distinct requests beyond both old caps while preserving fences',async()=>{
 const db=setup(),env={OFFICE_AI_TASK_QUOTA_UNLIMITED:'1',OFFICE_AI_TEST_QUOTA_ENABLED:'1'};
 for(let i=1;i<=3;i++)assert.equal((await aiQuota(db,owner,data(i),now)).granted,true);
 assert.equal((await aiQuota(db,owner,data(4),now)).granted,false);
 assert.deepEqual(await aiQuota(db,owner,{action:'ai_quota_status'},now,env),{appRateLimited:false,ownCap:null,totalCap:null,nextAvailableAt:null});
 for(let i=4;i<=103;i++)assert.equal((await aiQuota(db,owner,data(i),now,env)).granted,true);
 for(let i=1;i<=20;i++)assert.equal((await aiQuota(db,other,data(i),now,env)).granted,true);
 assert.equal((await aiQuota(db,owner,data(103),now,env)).granted,false);
 await assert.rejects(aiQuota(db,owner,{...data(103),fingerprint:'c'.repeat(64)},now,env),{status:409});
 await assert.rejects(aiQuota(db,owner,{...data(103,'ai_quota_finish'),lease:'c'.repeat(64),status:'completed'},now,env),{status:409});
 assert.equal((await aiQuota(db,owner,{...data(103,'ai_quota_finish'),status:'completed'},now,env)).status,'completed');
 assert.equal((await aiQuota(db,other,data(103,'ai_quota_get'),now,env)).status,'unknown');
 await assert.rejects(aiQuota(db,owner,data(103,'ai_test_reserve'),now,env),{status:409});
 assert.equal((await aiQuota(db,owner,data(104,'ai_test_reserve'),now,env)).granted,true);
 await assert.rejects(aiQuota(db,owner,data(104),now,env),{status:409});
 assert.equal((await aiQuota(db,owner,data(105),now)).status,'quota_exhausted');
});

test('Cohere Production policy requires unexpired verified exact slot and leaves other providers unchanged',async()=>{
 const {enabledProviders,taskModelAllowed,testProviders}=await import('./ai-provider-policy.mjs');
 const env={OFFICE_AUTH_ENV:'production',OFFICE_AI_EXTENDED_FREE_PROVIDERS:'Cohere,Z.ai',OFFICE_AI_EVALUATION_MODE:'1',OFFICE_AI_TEST_QUOTA_ENABLED:'1',OFFICE_AI_EVAL_TEST_PROVIDERS:'Cohere'};
 const model='command-a-plus-05-2026',identity={role:'emma',revision:4,slot:'primary'};
 assert.ok(testProviders(env).includes('Cohere'));
 assert.ok(!enabledProviders(env,now).includes('Cohere'));
 const approved={...env,OFFICE_AI_COHERE_PRODUCTION_UNTIL:String(now+600),OFFICE_AI_COHERE_PRODUCTION_SLOTS:'emma:4:primary,luna:2:primary'};
 assert.ok(taskModelAllowed('Cohere',model,approved,now,identity));
 assert.ok(taskModelAllowed('Groq','fixture',approved,now));
 for(const args of [
  ['command-a-plus-other',approved,now,identity],
  [model,approved,now+600,identity],
  [model,approved,now,{...identity,revision:5}],
  [model,approved,now,{...identity,slot:'fallback'}],
  [model,{...approved,OFFICE_AI_COHERE_PRODUCTION_SLOTS:'emma:4:primary,invalid'},now,identity],
 ])assert.equal(taskModelAllowed('Cohere',...args),false);
});
