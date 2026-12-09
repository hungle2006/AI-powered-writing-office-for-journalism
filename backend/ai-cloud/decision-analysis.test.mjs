import test from 'node:test';
import assert from 'node:assert/strict';
import {QUESTIONS,validateAnalysis,PROTOCOL} from './decision-analysis.mjs';
import {handle} from './worker.mjs';
import {createHmac} from 'node:crypto';
function answer(){const answers={};for(const [k,q] of Object.entries(QUESTIONS)){
 if(q.type==='choice'){const choice=k==='intent'?'translation':'emma';answers[k]={type:'choice',choice,confidence:.91,probabilities:Object.fromEntries(Object.keys(q.criteria).map(x=>[x,x===choice?1:0]))}}
 else if(q.type==='score')answers[k]={type:'score',score:0,confidence:.9,probabilities:{'0':1,'1':0,'2':0,'3':0,'4':0}};
 else answers[k]={type:'noul',noul:['role_atlas','role_emma'].includes(k)?1:0};
}return {model:'clef-flash',answers,usage:{input_tokens:100,output_tokens:40,secret:'never'}}}
test('mixed contract validates all questions and strips unapproved fields',()=>{
 const result=validateAnalysis(answer());assert.equal(result.protocol,PROTOCOL);assert.equal(Object.keys(result.answers).length,23);assert.equal(result.answers.intent.choice,'translation');assert.equal(JSON.stringify(result).includes('never'),false);
 for(const alter of [r=>delete r.answers.lead,r=>r.answers.intent.probabilities.translation=.2,r=>r.answers.complexity.score=4,r=>r.answers.role_mia.noul=NaN]){const r=answer();alter(r);assert.throws(()=>validateAnalysis(r))}
});
test('signed v2 request uses one inference and persists existing ledger outcome',async()=>{
 const owner='11111111-1111-1111-1111-111111111111',id='22222222-2222-2222-2222-222222222222',key='a'.repeat(64),now=Math.floor(Date.now()/1000);let calls=0;
 const env={INTELLIGENCE_ENABLED:'1',INTELLIGENCE_FREE_CONFIRMED:'1',INTELLIGENCE_OWNER_ID:owner,INTELLIGENCE_SIGNING_KEY:key,INTELLIGENCE_APPROVED_UNTIL:String(now+3600),DB:{prepare(s){return {bind(...args){return {first:async()=>({request_id:s.startsWith('INSERT')?args[0]:args[1]})}}}}},AI:{run:async(model,p)=>{calls++;assert.equal(model,'@cf/cloudflare/clef-flash');assert.deepEqual(p.questions,QUESTIONS);return answer()}}};
 const body=JSON.stringify({owner_id:owner,request_id:id,goal:'Dịch tin về dịch bệnh sang tiếng Anh',consent:true,protocol:PROTOCOL});
 const signature=createHmac('sha256',Buffer.from(key,'hex')).update('atlas.v1\nPOST\n/v1/decide\n'+now+'\n'+body).digest('hex');
 const req=new Request('https://fixture.invalid/v1/decide',{method:'POST',headers:{'content-type':'application/json','X-Atlas-Timestamp':String(now),'X-Atlas-Signature':signature},body});
 const r=await handle(req,env,now);assert.equal(r.status,200);const d=await r.json();assert.equal(d.analysis.answers.intent.choice,'translation');assert.equal(d.recorded,true);assert.equal(calls,1);
});
