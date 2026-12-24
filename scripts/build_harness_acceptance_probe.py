"""Generate a real-module SQL probe restricted to a new disposable D1."""
import json,sys,uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];CF=ROOT/'backend/cloudflare'
id=sys.argv[1]
if str(uuid.UUID(id))!=id or id in {'95d596c3-af80-4a96-a446-047a7f846a93','ef157919-d998-4a23-807f-04ca0b4fb1f7'}:raise SystemExit('isolated D1 required')
module=(CF/'workflow-runtime.mjs').read_text(encoding="utf-8").replace("import {validProviderModel,taskModelAllowed} from './ai-provider-policy.mjs';",'').replace("import {backgroundReceipt,listBackgroundCandidates,recordBackgroundGrant,requireBackgroundClaim} from './workflow-background.mjs';",'').replace('export async function','async function')
policy=(CF/'ai-provider-policy.mjs').read_text(encoding="utf-8").replace('export ','')
background=(CF/'workflow-background.mjs').read_text(encoding="utf-8").replace('export ','')
schemas=[(CF/f).read_text(encoding="utf-8") for f in ['schema.sql','migration-ai-ledger.sql','migration-ai-tasks.sql','migration-ai-reviews.sql','migration-ai-workflows.sql','migration-workflow-runtime.sql','migration-workflow-background.sql']]
print('async () => {const databaseId='+json.dumps(id)+';'+policy+'const {backgroundReceipt,listBackgroundCandidates,recordBackgroundGrant,requireBackgroundClaim}=(()=>{'+background+';return {backgroundReceipt,listBackgroundCandidates,recordBackgroundGrant,requireBackgroundClaim};})();'+module+'\nconst schemas='+json.dumps(schemas)+';'+r'''
const path=`/accounts/${accountId}/d1/database/${databaseId}`;
const m=await cloudflare.request({method:'GET',path});if(m.result.name!=='p1-harness-acceptance-20261210')throw Error('Wrong database');
async function query(sql,params=[]){const r=await cloudflare.request({method:'POST',path:path+'/query',body:{sql,params}});if(!r.success||r.result.some(x=>!x.success))throw Error('Query failed');return r.result;}
const before=(await query("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE '_cf_%'"))[0].results;if(before.length)throw Error('Requires new database');
const db={prepare(sql){return {sql,args:[],bind(...args){this.args=args;return this},async first(){return (await query(sql,this.args))[0].results[0]||null},async all(){return (await query(sql,this.args))[0]},async run(){return (await query(sql,this.args))[0]}}},async batch(stmts){const r=await cloudflare.request({method:'POST',path:path+'/query',body:{batch:stmts.map(s=>({sql:s.sql,params:s.args}))}});if(!r.success||r.result.some(x=>!x.success))throw Error('Batch failed');return r.result;}};
for(const sql of schemas)await query(sql);await query(schemas.at(-1));
const checks=[],check=(x,label)=>{if(!x)throw Error(label);checks.push(label)},reject=async(fn,status,label)=>{try{await fn()}catch(e){check(e.status===status,label);return}throw Error('Expected rejection '+label)};
const owner='11111111-1111-1111-1111-111111111111',other='22222222-2222-2222-2222-222222222222',pid='33333333-3333-3333-3333-333333333333',wid='44444444-4444-4444-4444-444444444444',now=Math.floor(Date.now()/1000),env={OFFICE_HARNESS_ENABLED:'1'};
await query('INSERT INTO users(id,email,password_hash) VALUES(?,?,?),(?,?,?)',[owner,'harness-a@example.invalid','fixture',other,'harness-b@example.invalid','fixture']);await query("INSERT INTO projects(id,owner_id,payload) VALUES(?,?,'{}')",[pid,owner]);
const node=(id)=>({id,request_id:(id==='a'?'aaaaaaaa':id==='b'?'bbbbbbbb':'cccccccc')+'-1111-1111-1111-111111111111',role:'leo',kind:'tool',tool:'statistics',deps:[],parameters:{values:[1,2,3]},instruction:'fixture',memory_ids:[],priority:0});
const call=(action,d={},who=owner,at=now)=>runtimeAction(db,env,who,{action:'ai_workflow_runtime_'+action,workflow_id:wid,...d},at);
const args={project_id:pid,project_revision:1,project_sha256:'a'.repeat(64),goal:'D1 isolated SQL acceptance',nodes:['a','b','c'].map(node),priority:0};
await Promise.all([call('create',args),call('create',args)]);check((await call('get')).workflow.nodes.length===3,'concurrent idempotent creation');await reject(()=>call('get',{},other),404,'owner isolation');
const previews={};for(const task_id of ['a','b','c'])previews[task_id]=await call('prepare',{task_id,version:1,input_sha256:'b'.repeat(64)});
const claim=(task_id,lease)=>call('claim',{task_id,version:previews[task_id].version,input_sha256:'b'.repeat(64),lease,phase:'computing'});
const races=await Promise.all([claim('a','c'.repeat(64)),claim('a','d'.repeat(64))]);check(races.filter(x=>x.granted).length===1,'atomic single winner');
check((await claim('b','e'.repeat(64))).granted,'second independent claim');check(!(await claim('c','f'.repeat(64))).granted,'owner concurrency maximum two');
const winner=races[0].granted?'c':'d';await call('control',{command:'cancel',version:1});const finished=await call('finish',{task_id:'a',lease:winner.repeat(64),state:'completed',result:{schema:'office.harness-result.v1',provider_outcome:'completed',llm_calls:0}});check(finished.state==='cancelled','late completion cannot uncancel');await reject(()=>call('control',{command:'resume',version:2}),409,'cancel cannot resume');await reject(()=>call('finish',{task_id:'a',lease:winner.repeat(64),state:'completed',result:{schema:'office.harness-result.v1'}}),409,'duplicate completion rejected');
const memory={action:'ai_workflow_memory_put',project_id:pid,memory_id:'55555555-5555-5555-5555-555555555555',version:0,scope:'project',title:'fixture',content:'user supplied',ttl:60};check((await runtimeAction(db,env,owner,memory,now)).version===1,'scoped memory write');await reject(()=>runtimeAction(db,env,owner,memory,now),409,'memory stale version');check((await runtimeAction(db,env,owner,{...memory,action:'ai_workflow_memory_list'},now+61)).memories.length===0,'memory TTL expiry');
check((await query('PRAGMA foreign_key_check'))[0].results.length===0,'foreign key integrity');return {schema:'office.harness.d1-acceptance.v1',databaseId,isolated:true,passed:checks.length,checks,liveInference:false};}
''')
