import {runtimeAction} from './workflow-runtime.mjs';
import {validProviderModel,taskModelAllowed} from './ai-provider-policy.mjs';
const roles=['atlas','sofia','leo','noah','oliver','kai','mia','eva','emma','luna','hugo','iris'];
const uuid=x=>typeof x==='string'&&/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(x);
const fail=(status,message)=>{throw Object.assign(new Error(message),{status})};
const validSlot=(s,role,name)=>s&&typeof s==='object'&&validProviderModel(s.provider,s.model)&&s.connection==='vault-'+role+'-'+name;
function validate(plan){
 if(!Array.isArray(plan)||plan.length<2||plan.length>12||plan[0]?.role!=='atlas')fail(400,'Quy trình cần Atlas và ít nhất một nhân sự');
 let last=-1;const ids=new Set();
 return plan.map(s=>{
  const i=roles.indexOf(s?.role);
  if(i<=last||i<0||!uuid(s.request_id)||ids.has(s.request_id)||!Number.isSafeInteger(s.revision)||s.revision<1||typeof s.auto!=='boolean'||!validSlot(s.primary,s.role,'primary')||(s.auto&&!validSlot(s.fallback,s.role,'fallback'))||(!s.auto&&s.fallback!==null))fail(400,'Kế hoạch không hợp lệ');
  last=i;ids.add(s.request_id);
  const clean=x=>({provider:x.provider,model:x.model,connection:x.connection});
  return {role:s.role,request_id:s.request_id,revision:s.revision,primary:clean(s.primary),fallback:s.auto?clean(s.fallback):null,auto:s.auto};
 });
}
export async function workflowAction(db,env,owner,d,now){
 if(d.action.startsWith('ai_workflow_runtime_')||d.action.startsWith('ai_workflow_memory_'))return runtimeAction(db,env,owner,d,now);
 if(env.OFFICE_AI_WORKFLOW_ENABLED!=='1')fail(503,'Bộ điều phối chưa bật');
 const q=(s,...args)=>db.prepare(s).bind(...args);
 if(d.action==='ai_workflow_list'){
  const r=await q("SELECT workflow_id,goal,created_at FROM ai_workflows WHERE owner_id=? AND json_type(plan_json)='array' ORDER BY created_at DESC,workflow_id DESC LIMIT 30",owner).all();
  return {workflows:r.results};
 }
 if(!uuid(d.workflow_id))fail(400,'ID quy trình không hợp lệ');
 if(d.action==='ai_workflow_create'){
  if(typeof d.goal!=='string'||!d.goal.trim()||d.goal.length>1500)fail(400,'Đề tài không hợp lệ');
  const stages=validate(d.plan);
  if(stages.some(s=>!taskModelAllowed(s.primary.provider,s.primary.model,env,now,{role:s.role,revision:s.revision,slot:"primary"})||(s.auto&&!taskModelAllowed(s.fallback.provider,s.fallback.model,env,now,{role:s.role,revision:s.revision,slot:"fallback"}))))fail(409,'Nhà cung cấp chưa được bật trên Cloud');
  const plan=JSON.stringify(stages);
  // Atomic count limit; identical repeated creation is read-only.
  const r=await q("INSERT INTO ai_workflows(owner_id,workflow_id,goal,plan_json,created_at) SELECT ?,?,?,?,? WHERE (SELECT COUNT(*) FROM ai_workflows WHERE owner_id=?)<100 AND NOT EXISTS(SELECT 1 FROM ai_request_ledger l,json_each(?) p WHERE l.owner_id=? AND l.request_id=json_extract(p.value,'$.request_id')) ON CONFLICT(owner_id,workflow_id) DO NOTHING RETURNING workflow_id",owner,d.workflow_id,d.goal,plan,now,owner,plan,owner).first();
  if(!r){const prev=await q('SELECT goal,plan_json FROM ai_workflows WHERE owner_id=? AND workflow_id=?',owner,d.workflow_id).first();if(!prev||prev.goal!==d.goal||prev.plan_json!==plan)fail(409,'Quy trình đã tồn tại hoặc đã đạt giới hạn 100 quy trình')}
 }
 if(!['ai_workflow_get','ai_workflow_create'].includes(d.action))fail(400,'Thao tác quy trình không hợp lệ');
 const row=await q('SELECT workflow_id,goal,plan_json,created_at FROM ai_workflows WHERE owner_id=? AND workflow_id=?',owner,d.workflow_id).first();
 if(!row)fail(404,'Không tìm thấy quy trình');
 if(!Array.isArray(JSON.parse(row.plan_json)))fail(409,'Mở quy trình này qua Unified Harness');
 const plan=validate(JSON.parse(row.plan_json));
 const records=await q("SELECT l.request_id,l.status,t.role,r.decision,t.draft IS NOT NULL AS has_draft FROM ai_request_ledger l LEFT JOIN ai_task_records t USING(owner_id,request_id) LEFT JOIN ai_task_reviews r USING(owner_id,request_id) WHERE l.owner_id=? AND l.request_id IN (SELECT json_extract(value,'$.request_id') FROM json_each(?))",owner,row.plan_json).all();
 const stages=plan.map(s=>{const r=records.results.find(x=>x.request_id===s.request_id);return {...s,status:r?r.status:'pending',decision:r?.decision||null,has_draft:r?.has_draft===1&&r.role===s.role}});
 return {workflow:{workflow_id:row.workflow_id,goal:row.goal,created_at:row.created_at,stages}};
}
