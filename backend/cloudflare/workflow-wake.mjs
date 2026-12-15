import {backgroundReceipt,listBackgroundCandidates} from './workflow-background.mjs';
import {runtimeAction} from './workflow-runtime.mjs';
import {backgroundModelScope} from './workflow-background-model-scope.mjs';

const protocol = 'office.harness-wake.v1';
const target = 'https://ai-writing-office.vercel.app/api/cloud';
const hex = value => typeof value==='string' && /^[0-9a-f]{64}$/.test(value);
const uuid = value => typeof value==='string' && /^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(value);
const encode = value => new TextEncoder().encode(value);
const asHex = bytes => Array.from(new Uint8Array(bytes), b=>b.toString(16).padStart(2,'0')).join('');
const fail = (status,message)=>{throw Object.assign(Error(message),{status});};
const hasKeys = (obj,keys)=>obj && typeof obj==='object' && !Array.isArray(obj) &&
 Object.keys(obj).length===keys.length && keys.every(k=>Object.hasOwn(obj,k));

async function configuredOwner(db,env){
 if(env.OFFICE_HARNESS_ENABLED!=='1'||env.OFFICE_HARNESS_BACKGROUND_ENABLED!=='1'||!hex(env.OFFICE_HARNESS_WAKE_KEY))return null;
 const emails=(env.OFFICE_GOOGLE_ALLOWED_EMAILS||'').split(',').map(x=>x.trim()).filter(Boolean);
 if(emails.length!==1)return null;
 const row=await db.prepare('SELECT u.id FROM users u JOIN office_google_accounts a ON a.user_id=u.id WHERE u.email=?')
  .bind(emails[0]).first();
 return uuid(row?.id)?row.id:null;
}

async function sendWake(env,now,fetcher,statisticsOnly){
 const owner=await configuredOwner(env.DB,env);
 if(!owner)return {sent:false};
 const {candidates}=await listBackgroundCandidates(env.DB,env,owner,now,{statisticsOnly});
 if(!candidates.length)return {sent:false};
 const body=JSON.stringify({action:protocol,owner_id:owner,candidates});
 const key=await crypto.subtle.importKey('raw',Uint8Array.from(env.OFFICE_HARNESS_WAKE_KEY.match(/../g),x=>parseInt(x,16)),{name:'HMAC',hash:'SHA-256'},false,['sign']);
 const digest=asHex(await crypto.subtle.digest('SHA-256',encode(body)));
 const signature=asHex(await crypto.subtle.sign('HMAC',key,encode(protocol+'\n'+now+'\n'+digest)));
 const response=await fetcher(target,{method:'POST',redirect:'error',body,
  headers:{'Content-Type':'application/json','X-Office-Wake-Time':String(now),'X-Office-Wake-Signature':signature},
  signal:AbortSignal.timeout(!statisticsOnly&&env.OFFICE_HARNESS_BACKGROUND_MODELS_ENABLED==='1'?170000:15000)});
 if(response.body)await response.body.cancel();
 if(!response.ok)fail(503,'Background wake not acknowledged');
 return {sent:true};
}

export function runScheduledWake(env,now=Math.floor(Date.now()/1000),fetcher=fetch){
 return sendWake(env,now,fetcher,false);
}

// HTTP waitUntil has a shorter lifetime: never use an offline approval to
// dispatch a pending model, even when the model has a higher queue priority.
export function runImmediateStatisticsWake(env,now){
 return sendWake(env,now,fetch,true);
}

// Only the already-authenticated Vercel service can reach this operation.
// Derive the owner from the same single-account Google allowlist, not the body alone.
export async function backgroundScope(db,env,request,now,projectView){
 const owner=await configuredOwner(db,env);
 if(!owner||!hasKeys(request,['action','owner_id','candidate','operation','data'])||request.owner_id!==owner)fail(403,'Background scope unavailable');
 const {candidate:c,operation:op,data}=request;
 if(!hasKeys(c,['workflow_id','task_id','version','input_sha256'])||!uuid(c.workflow_id)||
  typeof c.task_id!=='string'||!/^[A-Za-z0-9_-]{1,40}$/.test(c.task_id)||
  !Number.isSafeInteger(c.version)||c.version<1||!hex(c.input_sha256))fail(400,'Invalid background scope');
 const modelResult=await backgroundModelScope(db,env,owner,c,op,data,now,runtimeAction);
 if(modelResult!==null)return modelResult;
 const q=(s,...args)=>db.prepare(s).bind(...args);
 const grant=await q(`
  SELECT j.project_id,n.version,n.lease,n.state,n.attempts,g.expires_at,
    (j.version=g.job_version AND j.control='queued' AND p.revision=j.project_revision) AS current,
   EXISTS(SELECT 1 FROM json_each(n.events_json) event
     WHERE json_extract(event.value,'$.dispatch')='background'
       AND json_extract(event.value,'$.claim_version')=g.node_version+1) AS background_started
  FROM ai_workflow_background_grants g
  JOIN ai_workflow_runtime_jobs j ON j.owner_id=g.owner_id AND j.workflow_id=g.workflow_id
  JOIN ai_workflow_runtime_nodes n ON n.owner_id=g.owner_id AND n.workflow_id=g.workflow_id AND n.task_id=g.task_id
  JOIN projects p ON p.owner_id=j.owner_id AND p.id=j.project_id
  WHERE g.owner_id=? AND g.workflow_id=? AND g.task_id=? AND g.node_version=?
    AND g.job_version<=j.version AND g.input_sha256=? AND n.kind='tool' AND n.tool='statistics'
 `,owner,c.workflow_id,c.task_id,c.version,c.input_sha256).first();
 if(!grant)fail(404,'Background approval unavailable');
 const ready=grant.current===1&&grant.attempts===0&&grant.version===c.version&&grant.state==='waiting_approval'&&grant.expires_at>now;
 const started=grant.background_started===1&&grant.attempts===1&&grant.expires_at+240>now;
 if(op==='ai_workflow_runtime_background_payload'&&ready&&hasKeys(data,['workflow_id','task_id'])&&
  data.workflow_id===c.workflow_id&&data.task_id===c.task_id)return {model:false};
 if(op==='get'&&ready&&hasKeys(data,['id'])&&data.id===grant.project_id){
  const p=await q('SELECT * FROM projects WHERE id=? AND owner_id=?',grant.project_id,owner).first();
  if(!p)fail(404,'Project unavailable');
  return {project:projectView(p)};
 }
 if(op==='ai_workflow_runtime_get'&&ready&&hasKeys(data,['workflow_id'])&&data.workflow_id===c.workflow_id){
  // A background grant permits reading one node, not the interactive workflow
  // getter (which returns peer drafts and reconciles unrelated leases).
  const row=await q(`
   SELECT j.project_id,j.project_revision,j.project_sha256,j.control,j.version AS job_version,
          w.goal,w.created_at,json_extract(w.plan_json,'$.execution_mode') AS mode,
          n.task_id,n.request_id,n.version,n.state,n.kind,n.tool,n.role,n.input_json
   FROM ai_workflow_background_grants g
   JOIN ai_workflow_runtime_nodes n USING(owner_id,workflow_id,task_id)
   JOIN ai_workflow_runtime_jobs j USING(owner_id,workflow_id)
   JOIN ai_workflows w USING(owner_id,workflow_id)
   JOIN projects p ON p.owner_id=j.owner_id AND p.id=j.project_id
   WHERE g.owner_id=? AND g.workflow_id=? AND g.task_id=? AND g.node_version=?
     AND g.input_sha256=? AND ${backgroundReceipt()} AND n.attempts=0
     AND n.kind='tool' AND n.tool='statistics' AND n.state='waiting_approval'
     AND j.control='queued' AND p.revision=j.project_revision
  `,owner,c.workflow_id,c.task_id,c.version,c.input_sha256,now,now).first();
  if(!row)fail(409,'Background operation held');
  const {project_id,project_revision,project_sha256,control,job_version,goal,created_at,mode,input_json,...node}=row;
  return {workflow:{project_id,project_revision,project_sha256,control,version:job_version,goal,
    execution_policy:mode==='assisted'?{mode,expired:now>=created_at+7200}:null,
    nodes:[{...node,input:JSON.parse(input_json)}]}};
 }
 if(op==='ai_workflow_runtime_background_claim'&&ready&&hasKeys(data,['workflow_id','task_id','version','input_sha256','lease','phase'])
   && data.workflow_id===c.workflow_id&&data.task_id===c.task_id&&data.version===c.version&&data.input_sha256===c.input_sha256)
  return runtimeAction(db,env,owner,{...data,action:op},now);
 if(op==='ai_workflow_runtime_finish'&&started&&hasKeys(data,['workflow_id','task_id','lease','state','result','error_code'])
   && data.workflow_id===c.workflow_id&&data.task_id===c.task_id&&hex(data.lease)&&data.lease===grant.lease)
  return runtimeAction(db,env,owner,{...data,action:op},now);
 fail(409,'Background operation held');
}
