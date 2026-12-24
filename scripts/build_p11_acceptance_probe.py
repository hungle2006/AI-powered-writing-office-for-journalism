"""Build a guarded probe using the actual decision-store module, for new D1 only."""
import json,sys,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];CF=ROOT/'backend/cloudflare'
protected={'95d596c3-af80-4a96-a446-047a7f846a93','ef157919-d998-4a23-807f-04ca0b4fb1f7'}
value=sys.argv[1]
if str(uuid.UUID(value))!=value or value in protected:raise SystemExit('requires isolated database')
module=(CF/'ai-decisions.mjs').read_text(encoding="utf-8").replace('export async function','async function')
schemas=[(CF/n).read_text(encoding="utf-8") for n in ('schema.sql','migration-ai-workflows.sql','migration-ai-decisions.sql')]
prefix='async () => {\nconst databaseId='+json.dumps(value)+',expectedName="office-p11-isolated-acceptance-20261209";\n'
body=r'''
const path='/accounts/90c90d03971e5659d09001d9f04b66a6/d1/database/'+databaseId;
const metadata=await cloudflare.request({method:'GET',path});
if(metadata.result?.name!==expectedName)throw Error('Database identity mismatch');
const query=async(sql,params=[])=>{const r=await cloudflare.request({method:'POST',path:path+'/query',body:{sql,params}});if(!r.success||r.result.some(x=>!x.success))throw Error('Query failed');return r.result;};
const before=await query("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE '_cf_%'");
if(before[0].results.length)throw Error('Requires empty disposable D1');
const checks=[];const check=(ok,name)=>{if(!ok)throw Error(name);checks.push(name)};
const rejects=async(fn,status,name)=>{try{await fn()}catch(e){check(e.status===status,name);return}throw Error('Expected rejection '+name)};
const db={prepare(sql){return {bind(...args){return {first:async()=>(await query(sql,args))[0].results[0]||null,all:async()=>(await query(sql,args))[0],run:async()=>(await query(sql,args))[0]}}}}};
await query(schemas[0]);await query(schemas[1]);
const owner='11111111-1111-1111-1111-111111111111',other='22222222-2222-2222-2222-222222222222',id='33333333-3333-3333-3333-333333333333',pid='44444444-4444-4444-4444-444444444444',wid='55555555-5555-5555-5555-555555555555';
await query('INSERT INTO users(id,email,password_hash) VALUES(?,?,?),(?,?,?)',[owner,'p11-a@example.invalid','fixture',other,'p11-b@example.invalid','fixture']);
await query('INSERT INTO projects(id,owner_id,payload) VALUES(?,?,?)',[pid,owner,JSON.stringify({topic:'Existing synthetic project'})]);
const old=JSON.stringify((await query('SELECT id,payload,revision FROM projects'))[0].results);
await query(schemas[2]);await query(schemas[2]);
check(JSON.stringify((await query('SELECT id,payload,revision FROM projects'))[0].results)===old,'additive migration rerun preserves project');
const now=Math.floor(Date.now()/1000),env={OFFICE_DECISIONS_ENABLED:'1'},args={request_id:id,project_id:'',fingerprint:'a'.repeat(64),schema_version:'office.p11.v2'};
const call=(who,action,data={})=>decisionAction(db,env,who,{...args,...data,action},now);
const races=await Promise.all([call(owner,'ai_decision_reserve'),call(owner,'ai_decision_reserve')]);
check(races.filter(x=>x.granted).length===1,'concurrent duplicate reserved once');
check((await call(other,'ai_decision_get')).decision===null,'other owner cannot read decision');
await rejects(()=>call(owner,'ai_decision_reserve',{fingerprint:'b'.repeat(64)}),409,'same request rejects changed fingerprint');
await rejects(()=>call(other,'ai_decision_reserve',{project_id:pid}),404,'foreign project is rejected');
const goal='Synthetic translation goal';
const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(['office.decision.goal.v2',owner,goal])))),b=>b.toString(16).padStart(2,'0')).join('');
const primary={provider:'Groq',model:'fixture-model',connection:'vault-atlas-primary'},steps=[{role:'atlas',route:{primary,revision:1}},{role:'emma',route:{primary:{...primary,connection:'vault-emma-primary'},revision:1}}];
const result={protocol:'office.p11.v2',intent:{primary:'translation'},plan:{steps},audit:{goalHash:hash},needsReview:false};
await rejects(()=>call(owner,'ai_decision_finish',{fingerprint:'b'.repeat(64),state:'ready',result}),409,'stale finish cannot persist');
check((await call(owner,'ai_decision_finish',{state:'ready',result})).recorded===true,'exact finish persisted');
check((await call(owner,'ai_decision_cache')).decision.result.intent.primary==='translation','exact scoped cache can read');
check((await call(other,'ai_decision_cache')).decision===null,'cache does not cross owners');
check((await call(owner,'ai_decision_cache',{fingerprint:'b'.repeat(64)})).decision===null,'cache invalidates config fingerprint');
await rejects(()=>call(owner,'ai_decision_finish',{state:'ready',result}),409,'terminal result is immutable');
const plan=steps.map((s,i)=>({role:s.role,revision:1,primary:s.route.primary}));
await query('INSERT INTO ai_workflows(owner_id,workflow_id,goal,plan_json,created_at) VALUES(?,?,?,?,?)',[owner,wid,goal,JSON.stringify(plan),now]);
check((await call(owner,'ai_decision_bind',{workflow_id:wid})).bound===true,'decision binds exact owner workflow and goal');
await query('UPDATE ai_workflows SET goal=? WHERE workflow_id=?',['Different goal',wid]);
await rejects(()=>call(owner,'ai_decision_bind',{workflow_id:wid}),409,'changed goal rejects decision binding');
await call(other,'ai_decision_delete');check((await call(owner,'ai_decision_get')).decision!==null,'other owner deletion cannot erase snapshot');
check((await decisionAction(db,env,owner,{action:'ai_decision_get',request_id:id},now+7*86400)).decision===null,'expired snapshots not returned');
await decisionAction(db,env,owner,{action:'ai_decision_list'},now+7*86400);
check((await query('SELECT COUNT(*) AS n FROM ai_decisions'))[0].results[0].n===0,'expired snapshots purged on owner access');
check((await query('PRAGMA foreign_key_check'))[0].results.length===0,'foreign keys valid');
check(Object.values((await query('PRAGMA quick_check'))[0].results[0])[0]==='ok','D1 quick_check');
return {schema:'office.p11.d1-acceptance.v2',databaseId,isolated:true,passed:checks.length,checks,liveInference:false,googleOAuth:false};
}
'''
print(prefix+'const decisionAction=(()=>{'+module+';return decisionAction;})();\nconst schemas='+json.dumps(schemas)+';\n'+body)
