import {validProviderModel} from './ai-provider-policy.mjs';
// D1 owner is derived exclusively from the existing authenticated session.
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const uuid=x=>typeof x==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(x);
function fail(status,message){throw Object.assign(new Error(message),{status})}
// Bind human decisions to the exact owner, request and saved draft.
async function reviewDigest(owner,id,draft){
 const bytes=new TextEncoder().encode(JSON.stringify(['office.review.v1',owner,id,draft]));
 return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),x=>x.toString(16).padStart(2,'0')).join('');
}
// Limits are server-controlled, in reserved attempt units (2 per request).
// Default stays unchanged until an operator explicitly configures both caps.
export function quotaPolicy(env={}){
 const own=env.OFFICE_AI_OWNER_ATTEMPTS_24H,total=env.OFFICE_AI_TOTAL_ATTEMPTS_24H;
 if(own===undefined&&total===undefined)return {ownCap:6,totalCap:24};
 const valid=(s,min,max)=>typeof s==='string'&&/^[1-9][0-9]{0,2}$/.test(s)&&Number(s)>=min&&Number(s)<=max&&Number(s)%2===0;
 if(!valid(own,6,48)||!valid(total,24,192)||Number(total)<Number(own))fail(503,'Cấu hình hạn mức AI chưa hợp lệ');
 return {ownCap:Number(own),totalCap:Number(total)};
}
export async function aiQuota(db,owner,d,now=Math.floor(Date.now()/1000),env={}){
 if(!uuid(owner))fail(401,'Cần đăng nhập');
 const q=(sql,...args)=>db.prepare(sql).bind(...args);
 // Conservative fixed request-count limits; two provider attempts reserved per request.
 // Keep reservations even after failure, including ambiguous completion.
 const cutoff=now-86400;
 const separateTests=env.OFFICE_AI_TEST_QUOTA_ENABLED==='1';
 if(d.action==='ai_test_status'){
  if(!separateTests)return {enabled:false};
  // A missing migration is a closed gate, never authorization to call a provider.
  await q('SELECT request_id FROM ai_connection_tests LIMIT 1').first();
  return {enabled:true,appRateLimited:false,countsTowardTaskQuota:false};
 }
 // Read/review remains available even with invalid quota configuration.
 const unlimitedTasks=env.OFFICE_AI_TASK_QUOTA_UNLIMITED==='1';
 const {ownCap,totalCap}=!unlimitedTasks&&['ai_quota_status','ai_quota_reserve','ai_task_reserve'].includes(d.action)?quotaPolicy(env):{ownCap:6,totalCap:24};
 if(d.action==='ai_quota_status'){
  if(unlimitedTasks){
   // Keep the durable ledger available, but do not scan usage or impose a count cap.
   await q('SELECT request_id FROM ai_request_ledger LIMIT 1').first();
   return {appRateLimited:false,ownCap:null,totalCap:null,nextAvailableAt:null};
  }
  const row=await q('SELECT COALESCE(SUM(CASE WHEN owner_id=? THEN reserved ELSE 0 END),0) AS own, COALESCE(SUM(reserved),0) AS total FROM ai_request_ledger WHERE created_at>?',owner,cutoff).first();
  const next=async(used,cap,forOwner)=>{
   const needed=used-cap+2;if(needed<=0)return now;
   const filter=forOwner?' AND owner_id=?':'';
   const query='SELECT MIN(created_at) AS first FROM (SELECT created_at,SUM(reserved) OVER (ORDER BY created_at RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS freed FROM ai_request_ledger WHERE created_at>?'+filter+') WHERE freed>=?';
   const value=await q(query,cutoff,...(forOwner?[owner]:[]),needed).first();
   return Number.isSafeInteger(value?.first)?value.first+86400:null;
  };
  let nextAvailableAt=null;
  if(row.own>ownCap-2||row.total>totalCap-2){
   const a=await next(row.own,ownCap,true),b=await next(row.total,totalCap,false);
   if(a!==null&&b!==null)nextAvailableAt=Math.max(a,b);
  }
  return {own:row.own,ownCap,total:row.total,totalCap,windowSeconds:86400,nextAvailableAt};
 }
 if(d.action==='ai_task_overview'){
  // Counts cover all owner-saved V1 tasks, not the 30-item history window.
  // A reservation is not proof of running inference; review is a held outcome.
  const result=await q("SELECT t.role,l.status,r.decision,COUNT(*) AS count FROM ai_task_records t JOIN ai_request_ledger l USING(owner_id,request_id) LEFT JOIN ai_task_reviews r ON r.owner_id=t.owner_id AND r.request_id=t.request_id WHERE t.owner_id=? GROUP BY t.role,l.status,r.decision",owner).all();
  const roles=['atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris'];
  const empty=()=>({total:0,reserved:0,completed:0,failed:0,paused:0,review:0,waiting_approval:0,approved:0,rejected:0,revision_requested:0});
  const totals=empty(),byRole=roles.map(role=>({role,...empty()}));
  for(const row of result.results){
   const role=byRole.find(x=>x.role===row.role);
   if(!role||!['reserved','completed','failed','paused','review'].includes(row.status)||!Number.isSafeInteger(row.count)||row.count<1)fail(503,'Dữ liệu tổng quan không hợp lệ');
   if(row.decision!=null&&(row.status!=='completed'||!['approved','rejected','revision_requested'].includes(row.decision)))fail(503,'Dữ liệu duyệt không hợp lệ');
   for(const target of [totals,role]){
    target.total+=row.count;target[row.status]+=row.count;
    if(row.status==='completed')target[row.decision||'waiting_approval']+=row.count;
   }
  }
  return {schema:'office.command-summary.v1',scope:'saved_v1_tasks',as_of:now,totals,roles:byRole};
 }
 if(d.action==='ai_task_list'){
  const rows=await q("SELECT t.request_id,t.role,substr(t.prompt,1,100) AS title,l.status,l.created_at,t.finished_at,r.decision AS review_decision FROM ai_task_records t JOIN ai_request_ledger l USING(owner_id,request_id) LEFT JOIN ai_task_reviews r ON r.owner_id=t.owner_id AND r.request_id=t.request_id WHERE t.owner_id=? ORDER BY l.created_at DESC,t.request_id DESC LIMIT 30",owner).all();
  return {tasks:rows.results};
 }
 if(!uuid(d.request_id))fail(400,'ID yêu cầu không hợp lệ');
 if(d.action==='ai_task_get'){
  const task=await q("SELECT t.request_id,t.role,t.prompt,t.draft,t.provider,t.model,t.finished_at,l.status,l.created_at,r.decision AS review_decision,r.decided_at FROM ai_task_records t JOIN ai_request_ledger l USING(owner_id,request_id) LEFT JOIN ai_task_reviews r ON r.owner_id=t.owner_id AND r.request_id=t.request_id WHERE t.owner_id=? AND t.request_id=?",owner,d.request_id).first();
  if(task?.status==='completed'&&task.draft)task.review_sha256=await reviewDigest(owner,d.request_id,task.draft);
  return {task:task||null};
 }
 if(d.action==='ai_task_decide'){
  if(!hex(d.review_sha256)||!['approved','rejected','revision_requested'].includes(d.decision))fail(400,'Quyết định không hợp lệ');
  const task=await q("SELECT t.draft,l.status FROM ai_task_records t JOIN ai_request_ledger l USING(owner_id,request_id) WHERE t.owner_id=? AND t.request_id=?",owner,d.request_id).first();
  if(!task)fail(404,'Không tìm thấy nhiệm vụ');
  if(task.status!=='completed'||!task.draft||await reviewDigest(owner,d.request_id,task.draft)!==d.review_sha256)fail(409,'Bản nháp chưa sẵn sàng hoặc đã thay đổi');
  const row=await q("INSERT INTO ai_task_reviews(owner_id,request_id,draft_sha256,decision,decided_at) SELECT t.owner_id,t.request_id,?,?,? FROM ai_task_records t JOIN ai_request_ledger l USING(owner_id,request_id) WHERE t.owner_id=? AND t.request_id=? AND t.draft=? AND l.status='completed' ON CONFLICT(owner_id,request_id) DO NOTHING RETURNING decision,decided_at",d.review_sha256,d.decision,now,owner,d.request_id,task.draft).first();
  if(row)return {decision:row.decision,decided_at:row.decided_at};
  const prior=await q("SELECT decision,decided_at,draft_sha256 FROM ai_task_reviews WHERE owner_id=? AND request_id=?",owner,d.request_id).first();
  if(prior?.decision===d.decision&&prior.draft_sha256===d.review_sha256)return {decision:prior.decision,decided_at:prior.decided_at};
  fail(409,'Đã có quyết định hoặc bản nháp thay đổi');
 }
 if(d.action==='ai_quota_get'){
  const row=await q('SELECT status FROM ai_request_ledger WHERE owner_id=? AND request_id=?',owner,d.request_id).first();
  if(row)return {status:row.status};
  if(separateTests){const t=await q('SELECT status FROM ai_connection_tests WHERE owner_id=? AND request_id=?',owner,d.request_id).first();if(t)return {status:t.status}}
  return {status:'unknown'};
 }
 if(!hex(d.fingerprint)||!hex(d.lease))fail(400,'Reservation không hợp lệ');
 if(['ai_test_reserve','ai_test_finish'].includes(d.action)){
  if(!separateTests)fail(503,'Kiểm tra riêng chưa được bật');
  if(d.action==='ai_test_finish'){
   if(!['completed','paused','failed','review'].includes(d.status))fail(400,'Trạng thái không hợp lệ');
   const row=await q("UPDATE ai_connection_tests SET status=? WHERE owner_id=? AND request_id=? AND fingerprint=? AND lease=? AND status='reserved' RETURNING status",d.status,owner,d.request_id,d.fingerprint,d.lease).first();
   if(!row)fail(409,'Reservation không còn hợp lệ');
   return {status:row.status};
  }
  const workflowGuard=(env.OFFICE_AI_WORKFLOW_ENABLED==='1'||env.OFFICE_HARNESS_ENABLED==='1')?" AND NOT EXISTS(SELECT 1 FROM ai_workflows w,json_each(CASE WHEN json_type(w.plan_json)='array' THEN w.plan_json ELSE COALESCE(json_extract(w.plan_json,'$.nodes'),'[]') END) p WHERE w.owner_id=? AND json_extract(p.value,'$.request_id')=?)":"";
  const row=await q("INSERT INTO ai_connection_tests(owner_id,request_id,fingerprint,lease,created_at,status) SELECT ?,?,?,?,?,'reserved' WHERE NOT EXISTS(SELECT 1 FROM ai_request_ledger WHERE owner_id=? AND request_id=?)"+workflowGuard+" ON CONFLICT(owner_id,request_id) DO NOTHING RETURNING status",owner,d.request_id,d.fingerprint,d.lease,now,owner,d.request_id,...(workflowGuard?[owner,d.request_id]:[])).first();
  if(row)return {granted:true,status:row.status};
  const prior=await q('SELECT status,fingerprint FROM ai_connection_tests WHERE owner_id=? AND request_id=?',owner,d.request_id).first();
  if(prior&&prior.fingerprint!==d.fingerprint)fail(409,'ID yêu cầu đã dùng cho nội dung khác');
  const task=await q('SELECT request_id FROM ai_request_ledger WHERE owner_id=? AND request_id=?',owner,d.request_id).first();
  if(task)fail(409,'ID thuộc nhiệm vụ đã ghi nhận');
  if(workflowGuard){const bound=await q("SELECT w.workflow_id FROM ai_workflows w,json_each(CASE WHEN json_type(w.plan_json)='array' THEN w.plan_json ELSE COALESCE(json_extract(w.plan_json,'$.nodes'),'[]') END) p WHERE w.owner_id=? AND json_extract(p.value,'$.request_id')=?",owner,d.request_id).first();if(bound)fail(409,'ID thuộc quy trình điều phối')}
  if(!prior)fail(409,'Không xác minh được yêu cầu kiểm tra');
  return {granted:false,status:prior.status};
 }
 if(['ai_quota_reserve','ai_task_reserve'].includes(d.action)){
  // Workflow stage IDs are bound to their owner, role, and ordered predecessors.
  // No browser-supplied workflow flag is forwarded by the ordinary gateway.
  let workflowGuard='',workflowArgs=[];
  if(env.OFFICE_AI_WORKFLOW_ENABLED==='1'&&env.OFFICE_HARNESS_ENABLED!=='1'){const unified=await q("SELECT w.workflow_id FROM ai_workflows w,json_each(json_extract(w.plan_json,'$.nodes')) n WHERE w.owner_id=? AND json_extract(n.value,'$.request_id')=?",owner,d.request_id).first();if(unified)fail(503,'Unified Harness is disabled')}

  if(env.OFFICE_AI_WORKFLOW_ENABLED==='1'||env.OFFICE_HARNESS_ENABLED==='1'){
   const runtime=env.OFFICE_HARNESS_ENABLED==='1'?await q('SELECT n.*,j.control FROM ai_workflow_runtime_nodes n JOIN ai_workflow_runtime_jobs j USING(owner_id,workflow_id) WHERE n.owner_id=? AND n.request_id=?',owner,d.request_id).first():null;
   if(runtime){
    if(d.workflow_id!==runtime.workflow_id||d.action!=='ai_task_reserve'||d.role!==runtime.role||runtime.kind!=='model'||runtime.control!=='queued'||runtime.expires_at<=now)fail(409,'Unified task is held or cancelled');
    workflowGuard=" AND EXISTS(SELECT 1 FROM ai_workflow_runtime_nodes n JOIN ai_workflow_runtime_jobs j USING(owner_id,workflow_id) WHERE n.owner_id=? AND n.workflow_id=? AND n.request_id=? AND n.role=? AND j.control='queued' AND n.expires_at>? AND n.state IN('planning','researching','reading','retrieving','analyzing','computing','writing','reviewing') AND NOT EXISTS(SELECT 1 FROM json_each(n.deps_json) dep LEFT JOIN ai_workflow_runtime_nodes prev ON prev.owner_id=n.owner_id AND prev.workflow_id=n.workflow_id AND prev.task_id=dep.value LEFT JOIN ai_task_reviews r ON r.owner_id=prev.owner_id AND r.request_id=prev.request_id WHERE prev.state IS NULL OR prev.state!='completed' OR r.decision IN('rejected','revision_requested')))";
    workflowArgs=[owner,d.workflow_id,d.request_id,d.role,now];
   }else{
   const bound=await q("SELECT w.workflow_id,p.key AS position,json_extract(p.value,'$.role') AS role,w.plan_json FROM ai_workflows w,json_each(CASE WHEN json_type(w.plan_json)='array' THEN w.plan_json ELSE COALESCE(json_extract(w.plan_json,'$.nodes'),'[]') END) p WHERE w.owner_id=? AND json_extract(p.value,'$.request_id')=?",owner,d.request_id).first();
   if(bound){
    if(d.workflow_id!==bound.workflow_id||d.action!=='ai_task_reserve'||d.role!==bound.role)fail(409,'ID thuộc quy trình điều phối');
    const blocked=await q("SELECT COUNT(*) AS n FROM json_each(?) p LEFT JOIN ai_request_ledger l ON l.owner_id=? AND l.request_id=json_extract(p.value,'$.request_id') LEFT JOIN ai_task_records t ON t.owner_id=l.owner_id AND t.request_id=l.request_id LEFT JOIN ai_task_reviews r ON r.owner_id=l.owner_id AND r.request_id=l.request_id WHERE CAST(p.key AS INTEGER)<? AND (l.status IS NULL OR l.status!='completed' OR t.draft IS NULL OR t.role!=json_extract(p.value,'$.role') OR r.decision IN ('rejected','revision_requested'))",bound.plan_json,owner,bound.position).first();
    if(blocked.n>0)fail(409,'Bước trước chưa hoàn tất hoặc cần sửa');
    // Re-check dependency and ownership inside the reservation INSERT, not just at preflight.
    workflowGuard=" AND EXISTS(SELECT 1 FROM ai_workflows w,json_each(CASE WHEN json_type(w.plan_json)='array' THEN w.plan_json ELSE COALESCE(json_extract(w.plan_json,'$.nodes'),'[]') END) p WHERE w.owner_id=? AND w.workflow_id=? AND json_extract(p.value,'$.request_id')=? AND json_extract(p.value,'$.role')=? AND NOT EXISTS(SELECT 1 FROM json_each(CASE WHEN json_type(w.plan_json)='array' THEN w.plan_json ELSE COALESCE(json_extract(w.plan_json,'$.nodes'),'[]') END) prev LEFT JOIN ai_request_ledger l ON l.owner_id=w.owner_id AND l.request_id=json_extract(prev.value,'$.request_id') LEFT JOIN ai_task_records t ON t.owner_id=l.owner_id AND t.request_id=l.request_id LEFT JOIN ai_task_reviews r ON r.owner_id=l.owner_id AND r.request_id=l.request_id WHERE CAST(prev.key AS INTEGER)<CAST(p.key AS INTEGER) AND (l.status IS NULL OR l.status!='completed' OR t.draft IS NULL OR t.role!=json_extract(prev.value,'$.role') OR r.decision IN ('rejected','revision_requested'))))";
    workflowArgs=[owner,d.workflow_id,d.request_id,d.role];
   }else if(d.workflow_id!==undefined)fail(409,'Không tìm thấy bước quy trình');
   else{workflowGuard=" AND NOT EXISTS(SELECT 1 FROM ai_workflows w,json_each(CASE WHEN json_type(w.plan_json)='array' THEN w.plan_json ELSE COALESCE(json_extract(w.plan_json,'$.nodes'),'[]') END) p WHERE w.owner_id=? AND json_extract(p.value,'$.request_id')=?)";workflowArgs=[owner,d.request_id]}
   }
  }else if(d.workflow_id!==undefined)fail(503,'Bộ điều phối chưa bật');
  if(separateTests){
   const existingTest=await q('SELECT request_id FROM ai_connection_tests WHERE owner_id=? AND request_id=?',owner,d.request_id).first();
   if(existingTest)fail(409,'ID thuộc kiểm tra kết nối');
   workflowGuard+=" AND NOT EXISTS(SELECT 1 FROM ai_connection_tests WHERE owner_id=? AND request_id=?)";workflowArgs.push(owner,d.request_id);
  }
  // One conditional atomic write, never authorize an existing reservation on retry.
  const budgetGuard=unlimitedTasks?'1=1':"(SELECT COALESCE(SUM(reserved),0) FROM ai_request_ledger WHERE owner_id=? AND created_at>?)<=? AND (SELECT COALESCE(SUM(reserved),0) FROM ai_request_ledger WHERE created_at>?)<=?";
  const budgetArgs=unlimitedTasks?[]:[owner,cutoff,ownCap-2,cutoff,totalCap-2];
  const reservation=q("INSERT INTO ai_request_ledger(owner_id,request_id,fingerprint,lease,created_at,reserved,status) SELECT ?,?,?,?,?,2,'reserved' WHERE "+budgetGuard+workflowGuard+" ON CONFLICT(owner_id,request_id) DO NOTHING RETURNING status",owner,d.request_id,d.fingerprint,d.lease,now,...budgetArgs,...workflowArgs);
  let row;
  if(d.action==='ai_task_reserve'){
   if(!['atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris'].includes(d.role)||typeof d.prompt!=='string'||!d.prompt.trim()||d.prompt.length>6000)fail(400,'Nhiệm vụ không hợp lệ');
   // Batch is transactional on D1. Missing task schema must roll back quota before inference.
   const record=q("INSERT INTO ai_task_records(owner_id,request_id,role,prompt) SELECT owner_id,request_id,?,? FROM ai_request_ledger WHERE owner_id=? AND request_id=? AND fingerprint=? AND lease=? AND status='reserved' ON CONFLICT(owner_id,request_id) DO NOTHING RETURNING request_id",d.role,d.prompt,owner,d.request_id,d.fingerprint,d.lease);
   const [a,b]=await db.batch([reservation,record]);
   row=a.results?.[0];
   if(row&&!b.results?.[0])fail(503,'Chưa xác minh được bản ghi nhiệm vụ');
  }else row=await reservation.first();
  if(row)return {granted:true,status:row.status};
  const existing=await q('SELECT status,fingerprint FROM ai_request_ledger WHERE owner_id=? AND request_id=?',owner,d.request_id).first();
  if(existing&&existing.fingerprint!==d.fingerprint)fail(409,'ID yêu cầu đã dùng cho nội dung khác');
  if(unlimitedTasks&&!existing)fail(409,'Không xác minh được yêu cầu nhiệm vụ');
  return {granted:false,status:existing?.status||'quota_exhausted'};
 }
 if(d.action==='ai_task_checkpoint'){
  if(typeof d.draft!=='string'||!d.draft.trim()||d.draft.length>12000||!validProviderModel(d.provider,d.model))fail(400,'Checkpoint không hợp lệ');
  const row=await q("UPDATE ai_task_records SET draft=?,provider=?,model=? WHERE owner_id=? AND request_id=? AND finished_at IS NULL AND (draft IS NULL OR substr(?,1,length(draft))=draft) AND EXISTS(SELECT 1 FROM ai_request_ledger l WHERE l.owner_id=? AND l.request_id=? AND l.fingerprint=? AND l.lease=? AND l.status='reserved') RETURNING request_id",d.draft,d.provider,d.model,owner,d.request_id,d.draft,owner,d.request_id,d.fingerprint,d.lease).first();
  if(!row)fail(409,'Checkpoint không còn hợp lệ');
  return {saved:true};
 }
 if(d.action==='ai_task_finish'){
  if(!['completed','paused','failed','review'].includes(d.status))fail(400,'Trạng thái không hợp lệ');
  const completed=d.status==='completed';
  const hasDraft=completed||(d.status==='review'&&d.draft!=null);
  if(hasDraft&&(typeof d.draft!=='string'||!d.draft.trim()||d.draft.length>12000||!validProviderModel(d.provider,d.model)))fail(400,'Bản nháp không hợp lệ');
  const record=q("UPDATE ai_task_records SET draft=?,provider=?,model=?,finished_at=? WHERE owner_id=? AND request_id=? AND finished_at IS NULL AND EXISTS(SELECT 1 FROM ai_request_ledger l WHERE l.owner_id=? AND l.request_id=? AND l.fingerprint=? AND l.lease=? AND l.status='reserved') RETURNING request_id",hasDraft?d.draft:null,hasDraft?d.provider:null,hasDraft?d.model:null,now,owner,d.request_id,owner,d.request_id,d.fingerprint,d.lease);
  const finish=q("UPDATE ai_request_ledger SET status=? WHERE owner_id=? AND request_id=? AND fingerprint=? AND lease=? AND status='reserved' AND EXISTS(SELECT 1 FROM ai_task_records t WHERE t.owner_id=? AND t.request_id=? AND t.finished_at=?) RETURNING status",d.status,owner,d.request_id,d.fingerprint,d.lease,owner,d.request_id,now);
  const [a,b]=await db.batch([record,finish]);
  if(!a.results?.[0]||!b.results?.[0])fail(409,'Reservation không còn hợp lệ');
  return {status:b.results[0].status};
 }
 if(d.action==='ai_quota_finish'){
  if(!['completed','paused','failed','review'].includes(d.status))fail(400,'Trạng thái không hợp lệ');
  const row=await q("UPDATE ai_request_ledger SET status=? WHERE owner_id=? AND request_id=? AND fingerprint=? AND lease=? AND status='reserved' AND NOT EXISTS(SELECT 1 FROM ai_task_records t WHERE t.owner_id=ai_request_ledger.owner_id AND t.request_id=ai_request_ledger.request_id) RETURNING status",d.status,owner,d.request_id,d.fingerprint,d.lease).first();
  if(!row)fail(409,'Reservation không còn hợp lệ');
  return {status:row.status};
 }
 fail(400,'Thao tác quota không hợp lệ');
}
