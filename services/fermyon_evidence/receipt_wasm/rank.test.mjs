import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {SCHEMA,rank} from './rank.mjs';
const digest=x=>createHash('sha256').update(x).digest('hex');
const row=(id,score,index,start=0,end=5)=>({source_id:id,source_sha256:digest(id),start,end,evidence_id:'ev-'+digest(`${id}:${digest(id)}:${start}:${end}`),source_index:index,relevance:score});
test('canonical order and receipt identity', async()=>{
 const a=row('s2',0.4,1),b=row('s1',0.9,0),c=row('s3',0.9,2);
 const r=await rank({schema:SCHEMA,candidates:[a,b,c]},digest);
 assert.deepEqual(r.ranked.map(x=>x.evidence_id),[b.evidence_id,c.evidence_id,a.evidence_id]);
 assert.equal(r.verification,'identity_and_order_only');assert.equal(r.llm_calls,0);
});
test('bad receipt, duplicates, unknown input rejected',async()=>{
 const a=row('s1',0.9,0);
 for(const candidates of [[{...a,evidence_id:'bad'}],[a,a],[{...a,text:'private document'}],[{...a,relevance:Infinity}]])await assert.rejects(rank({schema:SCHEMA,candidates},digest));
});
