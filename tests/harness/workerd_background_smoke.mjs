// Isolated workerd/D1 fixture. Its outbound service intercepts every request.
import assert from 'node:assert/strict';
import {createHash,createHmac,randomUUID} from 'node:crypto';
import {readFileSync,readdirSync} from 'node:fs';
import {execFileSync} from 'node:child_process';
import {createRequire} from 'node:module';
import {resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {runtimeAction} from '../../backend/cloudflare/workflow-runtime.mjs';

assert.equal(process.argv.length, 3, 'Supply the isolated npm directory (see P1B_BACKGROUND_ACCEPTANCE.md)');
const local = createRequire(resolve(process.argv[2], 'package.json'));
assert.equal(local('miniflare/package.json').version, '5.20261208.1');
const {Miniflare} = local('miniflare');
const dir=fileURLToPath(new URL('../../backend/cloudflare',import.meta.url));
const names=['schema.sql','migration-ai-ledger.sql','migration-ai-tasks.sql',
 'migration-ai-reviews.sql','migration-ai-workflows.sql','migration-workflow-runtime.sql',
 'migration-workflow-background.sql','migration-google-contract.sql'];
const statements=JSON.parse(execFileSync('python',['-c',`
import json, sqlite3, sys
from pathlib import Path
out=[]
for path in sys.argv[1:]:
    stmt=''
    for line in Path(path).read_text().splitlines():
        if line.lstrip().startswith('--'): continue
        stmt += line + '\\n'
        if sqlite3.complete_statement(stmt):
            out.append(' '.join(stmt.splitlines()))
            stmt=''
    assert not stmt.strip(), path
print(json.dumps(out))
`,...names.map(n=>dir+'/'+n)],{encoding:'utf8'}));
const owner=randomUUID(),other=randomUUID(),project=randomUUID(),wid=randomUUID(),email='owner@example.invalid';
const key='a'.repeat(64);
const env={OFFICE_HARNESS_ENABLED:'1',OFFICE_HARNESS_BACKGROUND_ENABLED:'1',
 OFFICE_GOOGLE_ALLOWED_EMAILS:email,OFFICE_HARNESS_WAKE_KEY:key};
const deliveries=[];
const modules=Object.fromEntries(readdirSync(dir).filter(name=>name.endsWith('.mjs')&&!name.endsWith('.test.mjs'))
 .map(name=>[name,{type:'esm',contents:readFileSync(dir+'/'+name,'utf8')}]));
const bindings=Object.fromEntries(Object.entries(env).map(([name,value])=>[name,{type:'text',value}]));
const mf=new Miniflare({enableDevRegistry:false,workers:[{
 config:{name:'p1b-isolated',compatibilityDate:'2026-11-01',compatibilityFlags:['fetch_redirect_error'],
  manifest:{mainModule:'worker-google.mjs',modulesRoot:dir,modules},
  env:{...bindings,DB:{type:'d1',id:'office-test-d1'}}},
 dev:{unsafeRegisterWorker:false,outboundService:{type:'fetcher',handler:async request=>{
   assert.equal(request.url,'https://ai-writing-office.vercel.app/api/cloud');
   assert.equal(request.method,'POST');
   const body=await request.text(),stamp=request.headers.get('X-Office-Wake-Time');
   const digest=createHash('sha256').update(body).digest('hex');
   const expected=createHmac('sha256',Buffer.from(key,'hex')).update('office.harness-wake.v1\n'+stamp+'\n'+digest).digest('hex');
   assert.equal(request.headers.get('X-Office-Wake-Signature'),expected);
   deliveries.push(JSON.parse(body));
   return new Response(null,{status:204});
 }}}}]});
try{
 const db=await mf.getD1Database('DB');
 for(const sql of statements)await db.exec(sql);
 const q=(s,...params)=>db.prepare(s).bind(...params).run();
 const liveIndex=await db.prepare("SELECT name FROM sqlite_master WHERE type='index' AND name='workflow_background_live'").first();
 assert.equal(liveIndex.name,'workflow_background_live');
 await q('INSERT INTO users(id,email,password_hash) VALUES(?,?,?)',owner,email,'fixture');
 await q('INSERT INTO users(id,email,password_hash) VALUES(?,?,?)',other,'other@example.invalid','fixture');
 await q('INSERT INTO office_google_accounts VALUES(?,?)',owner,'isolated-owner-fixture');
 await q("INSERT INTO projects(id,owner_id,payload) VALUES(?,?,'{}')",project,owner);
 const worker=await mf.getWorker();
 const pulse=async()=>assert.equal((await worker.scheduled({cron:'*/5 * * * *'})).outcome,'ok');
 await pulse(); assert.equal(deliveries.length,0);
 const now=Math.floor(Date.now()/1000);
 const call=(action,extra={},who=owner)=>runtimeAction(db,env,who,{action:'ai_workflow_runtime_'+action,workflow_id:wid,...extra},now);
 await call('create',{project_id:project,project_revision:1,project_sha256:'a'.repeat(64),
  goal:'Isolated test',priority:0,nodes:[{id:'stat',request_id:randomUUID(),role:'leo',kind:'tool',tool:'statistics',
  deps:[],parameters:{values:[2,4,6]},instruction:'',memory_ids:[],priority:0}]});
 const hash='b'.repeat(64);
 const p=await call('prepare',{task_id:'stat',version:1,input_sha256:hash});
 const exact={task_id:'stat',version:p.version,input_sha256:hash};
 await pulse();assert.equal(deliveries.length,0);
 await call('background_grant',{...exact,job_version:1,protocol:'office.harness-background.v1',free:true,consent:true});
 await pulse();assert.deepEqual(deliveries,[{action:'office.harness-wake.v1',owner_id:owner,candidates:[{workflow_id:wid,...exact}]}]);
 const opts={...exact,phase:'computing'};
 const both=await Promise.allSettled([call('background_claim',{...opts,lease:'c'.repeat(64)}),
   call('claim',{...opts,lease:'d'.repeat(64)})]);
 assert.equal(both.filter(x=>x.value?.granted===true).length,1);
 await pulse();assert.equal(deliveries.length,1);
 const n=await db.prepare('SELECT attempts,events_json FROM ai_workflow_runtime_nodes WHERE workflow_id=?').bind(wid).first();
 assert.equal(n.attempts,1);
 const samples=JSON.parse(n.events_json).filter(e=>Object.hasOwn(e,'approved_queue_wait_seconds'));
 assert.deepEqual(samples.map(e=>e.approved_queue_wait_seconds),both[0].value?.granted?[0]:[]);
 // Control commands must fence the exact grant even if nobody has an app tab open.
 const controlId=randomUUID();
 const control=(action,extra={})=>call(action,{workflow_id:controlId,...extra});
 await control('create',{project_id:project,project_revision:1,project_sha256:'a'.repeat(64),
  goal:'Control affects grants',priority:0,nodes:[{id:'stat',request_id:randomUUID(),role:'leo',
  kind:'tool',tool:'statistics',deps:[],parameters:{values:[2,4,6]},instruction:'',memory_ids:[],priority:0}]});
 const grant=async()=>{
  const {workflow}=await control('get');
  const prepared=await control('prepare',{task_id:'stat',version:workflow.nodes[0].version,input_sha256:hash});
  await control('background_grant',{task_id:'stat',version:prepared.version,input_sha256:hash,
   job_version:workflow.version,protocol:'office.harness-background.v1',free:true,consent:true});
  return workflow.version;
 };
 const firstVersion=await grant();
 await control('control',{command:'pause',version:firstVersion});
 await pulse();assert.equal(deliveries.length,1,'A paused grant must not wake');
 await assert.rejects(control('control',{command:'resume',version:firstVersion}),{status:409});
 await control('control',{command:'resume',version:firstVersion+1});
 await pulse();assert.equal(deliveries.length,1,'Resuming must not reuse the pre-pause grant');
 const resumedVersion=await grant();
 await control('control',{command:'cancel',version:resumedVersion});
 await pulse();assert.equal(deliveries.length,1,'Cancelled grant must not wake');
 const cancelled=await db.prepare('SELECT state,attempts FROM ai_workflow_runtime_nodes WHERE workflow_id=?').bind(controlId).first();
 assert.deepEqual(cancelled,{state:'cancelled',attempts:0});
 console.log('PASS workerd Cron entrypoint, D1 migration, exact signed wake, shared claim, pause/resume/cancel grant fencing');
} finally{await mf.dispose();}
