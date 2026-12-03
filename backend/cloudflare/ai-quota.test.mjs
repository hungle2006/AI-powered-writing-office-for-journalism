import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {aiQuota} from './ai-quota.mjs';
const owner='11111111-1111-1111-1111-111111111111',other='22222222-2222-2222-2222-222222222222',now=1796300000;
const request=n=>String(n).padStart(8,'0')+'-1111-1111-1111-111111111111';
function setup(){
 const sql=new DatabaseSync(':memory:');sql.exec(readFileSync(new URL('./migration-ai-ledger.sql',import.meta.url),'utf8'));
 return {prepare(s){return {bind(...args){return {async first(){return sql.prepare(s).get(...args)||null}}}}}};
}
const data=(n,action='ai_quota_reserve')=>({action,request_id:request(n),fingerprint:'a'.repeat(64),lease:'b'.repeat(64)});
test('atomic reservation, duplicate, and owner isolation',async()=>{const db=setup();assert.equal((await aiQuota(db,owner,data(1),now)).granted,true);assert.equal((await aiQuota(db,owner,data(1),now)).granted,false);assert.equal((await aiQuota(db,other,data(1,'ai_quota_get'),now)).status,'unknown');await assert.rejects(aiQuota(db,owner,{...data(1),fingerprint:'c'.repeat(64)},now),{status:409})});
test('cap, no refund, and rolling window',async()=>{const db=setup();for(let i=1;i<=3;i++)assert.equal((await aiQuota(db,owner,data(i),now)).granted,true);assert.equal((await aiQuota(db,owner,data(4),now)).status,'quota_exhausted');await aiQuota(db,owner,{...data(1,'ai_quota_finish'),status:'failed'},now);assert.equal((await aiQuota(db,owner,data(4),now)).granted,false);assert.equal((await aiQuota(db,owner,data(4),now+86400)).granted,true)});
test('fenced completion and global cap',async()=>{const db=setup();for(let i=0;i<12;i++){const u=String(i+1).padStart(8,'0')+'-2222-2222-2222-222222222222';assert.equal((await aiQuota(db,u,data(1),now)).granted,true)}assert.equal((await aiQuota(db,owner,data(2),now)).granted,false);const u='00000001-2222-2222-2222-222222222222';await assert.rejects(aiQuota(db,u,{...data(1,'ai_quota_finish'),status:'completed',lease:'c'.repeat(64)},now),{status:409});assert.equal((await aiQuota(db,u,{...data(1,'ai_quota_finish'),status:'completed'},now)).status,'completed')});
