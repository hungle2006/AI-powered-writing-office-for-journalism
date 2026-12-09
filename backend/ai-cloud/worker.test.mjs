import test from "node:test";
import assert from "node:assert/strict";
import {createHmac} from "node:crypto";
import {handle,validateDecision} from "./worker.mjs";
const owner="11111111-1111-1111-1111-111111111111",id="22222222-2222-2222-2222-222222222222",key="a".repeat(64);
const now=Math.floor(Date.now()/1000),url="https://fixture.invalid/v1/decide";
const result={answers:{workflow:{type:"choice",choice:"science",confidence:.91,probabilities:{quick:.01,standard:.02,research:.02,science:.91,journalism:.02,data:.02}}}};
function fixture(){let calls=0,finish=0;const seen=new Set(),holds=new Set();const env={INTELLIGENCE_ENABLED:"1",INTELLIGENCE_FREE_CONFIRMED:"1",INTELLIGENCE_OWNER_ID:owner,INTELLIGENCE_SIGNING_KEY:key,INTELLIGENCE_APPROVED_UNTIL:String(now+172800),AI:{run:async(model,payload)=>{calls++;assert.equal(model,"@cf/cloudflare/clef-flash");assert.equal(payload.model,"clef-flash");return result}},DB:{prepare(sql){return {bind(...args){return {async first(){if(sql.startsWith("INSERT INTO atlas_decisions")){assert.ok(sql.includes("NOT EXISTS"));if(seen.has(args[0])||holds.has(args[3]))return null;seen.add(args[0]);return {request_id:args[0]}}if(sql.startsWith("SELECT day"))return holds.has(args[0])?{day:args[0]}:null;finish++;return {request_id:args[1]}},async run(){assert.ok(sql.startsWith("INSERT INTO office_ai_quota_holds"));holds.add(args[0]);return {success:true}}}}}}}};return {env,count:()=>calls,finish:()=>finish,holds}}
function req(overrides={},sign=true,stamp=now){const body=JSON.stringify({owner_id:owner,request_id:id,goal:"Viết bài báo khoa học",consent:true,...overrides});return new Request(url,{method:"POST",headers:{"Content-Type":"application/json","X-Atlas-Timestamp":String(stamp),"X-Atlas-Signature":sign?createHmac("sha256",Buffer.from(key,"hex")).update("atlas.v1\nPOST\n/v1/decide\n"+stamp+"\n"+body).digest("hex"):"0".repeat(64)},body})}
test("disabled by default; public health discloses no secrets",async()=>{const f=fixture();assert.equal((await handle(req(),{},now)).status,503);assert.equal((await handle(new Request("https://fixture.invalid/health"),{},now)).status,200);assert.equal(f.count(),0)});
test("invalid signature, expired timestamp, wrong owner and missing consent rejected",async()=>{const f=fixture();for(const r of [req({},false),req({},true,now-61),req({owner_id:id}),req({consent:false}),req({model:"anything"}),req({goal:"x".repeat(1501)})])assert.ok((await handle(r,f.env,now)).status>=400);assert.equal(f.count(),0)});
test("signed request runs fixed model once; duplicate never repeats",async()=>{const f=fixture();const a=await handle(req(),f.env,now);assert.equal(a.status,200);assert.equal((await a.json()).preset,"science");assert.equal((await handle(req(),f.env,now)).status,409);assert.equal(f.count(),1);assert.equal(f.finish(),1)});
test("unavailable ledger prevents inference and provider failure is held",async()=>{const f=fixture();f.env.DB={prepare(){throw Error("ledger")}};assert.equal((await handle(req(),f.env,now)).status,503);assert.equal(f.count(),0);const g=fixture();g.env.AI.run=async()=>{throw Error("private")};const a=await handle(req(),g.env,now);assert.equal((await a.json()).status,"review");assert.equal((await handle(req(),g.env,now)).status,409)});
test("strict probabilities and low confidence abstention",()=>{assert.equal(validateDecision(result).preset,"science");assert.equal(validateDecision({answers:{workflow:{...result.answers.workflow,confidence:.5}}}).status,"review");assert.throws(()=>validateDecision({answers:{workflow:{...result.answers.workflow,choice:"hacker"}}}));assert.throws(()=>validateDecision({answers:{workflow:{...result.answers.workflow,probabilities:{science:1}}}}))});

test("more than twenty unique decisions are allowed; duplicate remains blocked",async()=>{
 const f=fixture();
 for(let i=0;i<25;i++){const request_id="22222222-2222-2222-2222-"+String(i).padStart(12,"0");assert.equal((await handle(req({request_id}),f.env,now)).status,200)}
 assert.equal(f.count(),25);
 assert.equal((await handle(req({request_id:"22222222-2222-2222-2222-000000000000"}),f.env,now)).status,409);
});
test("documented daily quota blocks new inference until the UTC day changes",async()=>{
 const f=fixture();let attempts=0;
 f.env.AI.run=async()=>{attempts++;throw Object.assign(new Error("Private upstream detail"),{code:3036})};
 const first=await handle(req(),f.env,now);assert.equal(first.status,429);assert.equal((await first.json()).code,"daily_free_quota");assert.equal(attempts,1);
 const other="33333333-3333-3333-3333-333333333333";
 const second=await handle(req({request_id:other}),f.env,now);assert.equal(second.status,429);assert.equal(attempts,1);
 const tomorrow=now+86400;f.env.AI.run=async()=>{attempts++;return result};
 assert.equal((await handle(req({request_id:other},true,tomorrow),f.env,tomorrow)).status,200);assert.equal(attempts,2);
 assert.equal((await handle(req({},true,tomorrow),f.env,tomorrow)).status,409);
});
test("temporary capacity or unknown errors do not become daily quota holds",async()=>{
 const f=fixture();let attempts=0;f.env.AI.run=async()=>{attempts++;throw Object.assign(new Error("private"),{code:3040})};
 assert.equal((await handle(req(),f.env,now)).status,200);assert.equal(f.holds.size,0);
 f.env.AI.run=async()=>{attempts++;return result};
 assert.equal((await handle(req({request_id:"44444444-4444-4444-4444-444444444444"}),f.env,now)).status,200);assert.equal(attempts,2);
});
