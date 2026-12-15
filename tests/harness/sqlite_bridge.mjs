// Test-only JSON-lines bridge. Never deployed, no real accounts/credentials/network.
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import {createInterface} from 'node:readline';
import {backgroundScope,runScheduledWake} from '../../backend/cloudflare/workflow-wake.mjs';
import {runtimeAction} from '../../backend/cloudflare/workflow-runtime.mjs';
import {aiQuota} from '../../backend/cloudflare/ai-quota.mjs';
import {vaultAction} from '../../backend/cloudflare/ai-vault.mjs';
import {providerAdmission} from '../../backend/cloudflare/ai-provider-admission.mjs';
const sql=new DatabaseSync(':memory:');sql.exec('PRAGMA foreign_keys=ON');
for(const f of ['schema.sql','migration-ai-ledger.sql','migration-ai-tasks.sql','migration-ai-reviews.sql','migration-ai-workflows.sql','migration-workflow-runtime.sql','migration-workflow-background.sql','migration-google-contract.sql','migration-ai-vault.sql','migration-workflow-background-model.sql','migration-ai-provider-admission.sql','migration-agent-skills.sql','migration-runtime-events.sql'])sql.exec(readFileSync(new URL('../../backend/cloudflare/'+f,import.meta.url),'utf8'));
const owner='11111111-1111-1111-1111-111111111111',other='22222222-2222-2222-2222-222222222222',pid='33333333-3333-3333-3333-333333333333',now=1796860000;
for(const id of [owner,other])sql.prepare('INSERT INTO users(id,email,password_hash) VALUES(?,?,?)').run(id,id+'@example.invalid','fixture');
sql.prepare('INSERT INTO office_google_accounts VALUES(?,?)').run(owner,'fixture-subject');
let project={id:pid,revision:1,topic:'Fixture research',draft:'A sample contained 12 observations [S1].',sources:[{title:'Fixture excerpt',url:'https://example.invalid/study',text:'A sample contained 12 observations.'}]};
sql.prepare('INSERT INTO projects(id,owner_id,payload) VALUES(?,?,?)').run(pid,owner,JSON.stringify(project));
const db={prepare(s){return {bind(...p){return {first:async()=>sql.prepare(s).get(...p)||null,all:async()=>({results:sql.prepare(s).all(...p)}),run:async()=>sql.prepare(s).run(...p)}}}},async batch(stmts){sql.exec('BEGIN');try{const out=[];for(const stmt of stmts)out.push(await stmt.all());sql.exec('COMMIT');return out}catch(e){sql.exec('ROLLBACK');throw e}}};
const env={OFFICE_SCIENTIFIC_REVISIONS_ENABLED:'1',OFFICE_HARNESS_COMMUNICATION_ENABLED:'1',OFFICE_HARNESS_SKILLS_ENABLED:'1',OFFICE_HARNESS_ENABLED:'1',OFFICE_HARNESS_BACKGROUND_ENABLED:'1',OFFICE_GOOGLE_ALLOWED_EMAILS:owner+'@example.invalid',OFFICE_HARNESS_WAKE_KEY:'a'.repeat(64),OFFICE_HARNESS_ASSISTED_ENABLED:'1',OFFICE_AI_WORKFLOW_ENABLED:'1',OFFICE_AI_TASK_QUOTA_UNLIMITED:'1'};
const roles=['atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris'];
const vault=(role,publicOnly)=>({role,revision:1,auto:false,primary:{provider:'Groq',model:'fixture',connection:'vault-'+role+'-primary',approved_until:now+86400,...(publicOnly?{has_key:true}:{api_key:'fixture-only-never-persist'})},fallback:null,providers:['Groq'],testProviders:['Groq']});
for await(const line of createInterface({input:process.stdin})){
 try{
  const {action,...d}=JSON.parse(line),who=d.token_hash==='other'?other:owner;let result;
  if(action==='status')result={user:{id:who}};
  else if(action==='get'){if(d.id!==pid||who!==owner)throw Object.assign(Error('Project unavailable'),{status:404});result={project}}
  else if(action==='harness_background_scope')result=await backgroundScope(db,env,{action,...d},now,r=>({...JSON.parse(r.payload),id:r.id,revision:r.revision}));
  else if(action==='fixture_scheduled_wake'){
   let request=null;
   const scheduled=await runScheduledWake({...env,DB:db},now,async(url,options)=>{
    request={url,headers:options.headers,body:options.body,redirect:options.redirect};
    return new Response(null,{status:200});
   });
   result={...scheduled,request};
  }
  else if(action==='fixture_project_edit'){project={...project,revision:project.revision+1};sql.prepare('UPDATE projects SET revision=? WHERE id=?').run(project.revision,pid);result={project}}
  else if(action==='fixture_model_enable'){
   env.OFFICE_HARNESS_BACKGROUND_MODELS_ENABLED='1';env.OFFICE_AI_PROVIDER_QUOTA_ENABLED='1';
   env.OFFICE_AI_VAULT_KEY_V1='b'.repeat(64);
   env.OFFICE_AI_PROVIDER_LIMITS=JSON.stringify([{provider:'Groq',model:'fixture',rpm:30,tpm:1000000,rpd:1000,tpd:10000000,approved_until:now+86400,free_confirmed:true}]);
   for(const role of roles)await vaultAction(db,env,owner,{action:'ai_vault_save',role,revision:0,auto:false,free_confirmed:true,
    primary:{provider:'Groq',model:'fixture',api_key:'fixture-only-never-persist'},fallback:null},now);
   result={enabled:true};
  }
  else if(action==='ai_vault_list')result={roles:roles.map(r=>vault(r,true)),providers:['Groq'],testProviders:['Groq']};
  else if(action==='ai_vault_credentials')result=vault(d.role,false);
  else if(action==='ai_provider_reserve')result=await providerAdmission(db,env,who,d,now);
  else if(action.startsWith('ai_workflow_runtime_')||action.startsWith('ai_workflow_memory_'))result=await runtimeAction(db,env,who,{action,...d},now);
  else result=await aiQuota(db,who,{action,...d},now,env);
  process.stdout.write(JSON.stringify({ok:true,result})+'\n');
 }catch(e){process.stdout.write(JSON.stringify({ok:false,status:e.status||500,error:e.message})+'\n')}
}
