// Service capability restricted to one exact approved model node and its ledger.
import {backgroundModelFlag,requireBackgroundModel,sha256} from './workflow-background-model.mjs';
import {providerAdmission,providerLimits} from './ai-provider-admission.mjs';
import {vaultAction} from './ai-vault.mjs';
import {aiQuota} from './ai-quota.mjs';
const fail=(status,message)=>{throw Object.assign(new Error(message),{status});};
const need=(ok,message,status=409)=>{if(!ok)fail(status,message);};
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const keys=(value,names)=>value&&typeof value==='object'&&!Array.isArray(value)&&
 Object.keys(value).length===names.length&&names.every(name=>Object.hasOwn(value,name));

export async function backgroundModelScope(db,env,owner,c,op,data,now,runtime){
 if(env[backgroundModelFlag]!=='1')return null;
 const q=(sql,...params)=>db.prepare(sql).bind(...params);
 const row=await q(`SELECT n.*,j.control,j.version AS job_version,j.project_id,j.project_revision,
  j.project_sha256,p.revision AS current_project_revision,w.goal,w.created_at,w.plan_json,
  g.job_version AS approved_job_version,g.expires_at AS approval_expires_at,
  capsule.consent_json,capsule.payload_fingerprint,capsule.provider,capsule.model,capsule.vault_revision,capsule.reserved_tokens
  FROM ai_workflow_runtime_nodes n
  JOIN ai_workflow_runtime_jobs j USING(owner_id,workflow_id)
  JOIN ai_workflows w USING(owner_id,workflow_id)
  JOIN projects p ON p.owner_id=j.owner_id AND p.id=j.project_id
  JOIN ai_workflow_background_grants g USING(owner_id,workflow_id,task_id)
  JOIN ai_workflow_background_model_payloads capsule USING(owner_id,workflow_id,task_id)
  WHERE n.owner_id=? AND n.workflow_id=? AND n.task_id=? AND n.kind='model'
    AND g.node_version=? AND g.input_sha256=? AND capsule.node_version=g.node_version
    AND capsule.input_sha256=g.input_sha256`,owner,c.workflow_id,c.task_id,c.version,c.input_sha256).first();
 if(!row)return null;
 requireBackgroundModel(env,row);
 need(await sha256(row.consent_json)===c.input_sha256,'Stored model consent changed');
 const material=JSON.parse(row.consent_json),preview=material[1],payload=preview.payload;
 need(material[0]===owner&&preview.workflow_id===c.workflow_id&&preview.task_id===c.task_id&&
  preview.request_id===row.request_id&&preview.background_model_account_fingerprint===row.payload_fingerprint,
  'Stored model identity changed');
 const current=row.control==='queued'&&row.job_version===row.approved_job_version&&row.project_revision===row.current_project_revision;
 const ready=current&&row.attempts===0&&row.version===c.version&&row.state==='waiting_approval'&&row.approval_expires_at>now;
 const started=row.attempts===1&&hex(row.lease)&&row.expires_at+240>now&&JSON.parse(row.events_json).some(event=>
  event.dispatch==='background'&&event.claim_version===c.version+1);
 const live=started&&current&&row.expires_at>now&&row.approval_expires_at>now;
 const request=()=>need(data?.request_id===row.request_id,'Background request scope mismatch');
 if(op==='ai_workflow_runtime_background_payload'&&ready&&keys(data,['workflow_id','task_id'])&&
  data.workflow_id===c.workflow_id&&data.task_id===c.task_id)return {model:true,preview};
 if(op==='ai_workflow_runtime_get'&&ready&&keys(data,['workflow_id'])&&data.workflow_id===c.workflow_id){
  const deps=JSON.parse(row.deps_json);
  const {results}=await q(`SELECT task_id,state,result_json FROM ai_workflow_runtime_nodes
   WHERE owner_id=? AND workflow_id=? AND task_id IN(SELECT value FROM json_each(?))`,owner,c.workflow_id,row.deps_json).all();
  need(results.length===deps.length,'Background dependency unavailable');
  const mode=JSON.parse(row.plan_json).execution_mode;
  return {workflow:{workflow_id:c.workflow_id,project_id:row.project_id,project_revision:row.project_revision,
   project_sha256:row.project_sha256,goal:row.goal,control:row.control,version:row.job_version,
   execution_policy:mode==='assisted'?{mode,expired:now>=row.created_at+7200}:null,
   nodes:[{task_id:row.task_id,request_id:row.request_id,role:row.role,kind:row.kind,tool:null,state:row.state,
    version:row.version,attempts:row.attempts,input_sha256:row.prepared_sha256,input:JSON.parse(row.input_json)},
    ...results.map(dep=>({task_id:dep.task_id,state:dep.state,result:dep.result_json?JSON.parse(dep.result_json):null}))]}};
 }
 if(op==='ai_workflow_runtime_background_claim'&&ready&&
  keys(data,['workflow_id','task_id','version','input_sha256','lease','phase'])&&
  data.workflow_id===c.workflow_id&&data.task_id===c.task_id&&data.version===c.version&&data.input_sha256===c.input_sha256){
  providerLimits(env,row.provider,row.model,now);
  return runtime(db,env,owner,{...data,action:op},now);
 }
 if(op==='status'&&live&&keys(data,[]))return {user:{id:owner}};
 if(op==='ai_vault_credentials'&&live&&keys(data,['role'])&&data.role===row.role){
  const vault=await vaultAction(db,env,owner,{action:op,role:row.role},now);
  need(vault.revision===row.vault_revision&&vault.primary?.provider===row.provider&&vault.primary?.model===row.model,
   'Background vault revision changed');
  // A primary-only capability never discloses an unapproved fallback key.
  return {...vault,fallback:null,auto:false};
 }
 if(op==='ai_task_reserve'&&live&&keys(data,['request_id','fingerprint','lease','workflow_id','role','prompt'])){
  request();
  need(data.workflow_id===c.workflow_id&&data.role===row.role&&data.prompt===payload.task&&
    data.fingerprint===row.payload_fingerprint&&hex(data.lease),'Background reservation differs from approved payload');
  return aiQuota(db,owner,{...data,action:op},now,env);
 }
 if(op==='ai_provider_reserve'&&live&&keys(data,['request_id','fingerprint','lease','provider','model','role',
  'vault_revision','connection','reserved_tokens','system_prompt_utf8_bytes','max_output_tokens','mode'])){
  request();
  const policy=preview.background_model_policy;
  need(data.mode==='task'&&data.fingerprint===row.payload_fingerprint&&data.provider===row.provider&&data.model===row.model&&
   data.role===row.role&&data.vault_revision===row.vault_revision&&data.connection===payload.primary.connection&&
   data.reserved_tokens>=row.reserved_tokens&&data.system_prompt_utf8_bytes===policy.system_prompt_utf8_bytes&&
   data.max_output_tokens===policy.max_output_tokens,'Background provider admission mismatch');
  return providerAdmission(db,env,owner,data,now);
 }
 if(op==='ai_workflow_runtime_gate'&&live&&keys(data,['workflow_id','request_id'])&&data.workflow_id===c.workflow_id){
  request();return runtime(db,env,owner,{...data,action:op},now);
 }
 if(['ai_task_checkpoint','ai_task_finish'].includes(op)&&started){
  request();
  const required=['request_id','fingerprint','lease',...(op==='ai_task_checkpoint'?['draft','provider','model']:['status'])];
  const allowed=new Set([...required,'draft','provider','model']);
  need(data&&required.every(key=>Object.hasOwn(data,key))&&Object.keys(data).every(key=>allowed.has(key))&&
   data.fingerprint===row.payload_fingerprint&&hex(data.lease)&&
   (!Object.hasOwn(data,'provider')||(data.provider===row.provider&&data.model===row.model)),
   'Background ledger checkpoint scope mismatch');
  return aiQuota(db,owner,{...data,action:op},now,env);
 }
 if(op==='ai_workflow_runtime_finish'&&started&&keys(data,['workflow_id','task_id','lease','state','result','error_code'])&&
  data.workflow_id===c.workflow_id&&data.task_id===c.task_id&&data.lease===row.lease)
  return runtime(db,env,owner,{...data,action:op},now);
 fail(409,'Background model operation held');
}
