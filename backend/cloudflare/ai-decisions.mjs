// Owner comes exclusively from the existing authenticated session/HMAC bridge.
const id=x=>typeof x==='string'&&/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(x);
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const fail=(status,message)=>{throw Object.assign(new Error(message),{status})};
const view=r=>({request_id:r.request_id,state:r.state,created_at:r.created_at,expires_at:r.expires_at,workflow_id:r.workflow_id,result:r.result_json?JSON.parse(r.result_json):null});
export async function decisionAction(db,env,owner,d,now){
 if(env.OFFICE_DECISIONS_ENABLED!=='1')fail(503,'Lưu quyết định chưa bật');
 if(!id(owner))fail(401,'Cần đăng nhập');
 const q=(sql,...args)=>db.prepare(sql).bind(...args);
 // Lazy retention cleanup, scoped to this authenticated owner only.
 if(['ai_decision_list','ai_decision_reserve'].includes(d.action))await q('DELETE FROM ai_decisions WHERE owner_id=? AND expires_at<=?',owner,now).run();
 if(d.action==='ai_decision_list'){
  const r=await q('SELECT request_id,state,created_at,expires_at FROM ai_decisions WHERE owner_id=? AND expires_at>? ORDER BY created_at DESC LIMIT 30',owner,now).all();
  return {decisions:r.results};
 }
 if(!id(d.request_id))fail(400,'ID quyết định không hợp lệ');
 if(d.action==='ai_decision_get'){
  const r=await q('SELECT * FROM ai_decisions WHERE owner_id=? AND request_id=? AND expires_at>?',owner,d.request_id,now).first();return {decision:r?view(r):null};
 }
 if(d.action==='ai_decision_bind_task'){
  if(!id(d.task_request_id)||!hex(d.goal_hash))fail(400,'Liên kết nhiệm vụ không hợp lệ');
  const row=await q('SELECT result_json FROM ai_decisions WHERE owner_id=? AND request_id=? AND expires_at>?',owner,d.request_id,now).first();
  const ledger=await q('SELECT status FROM ai_request_ledger WHERE owner_id=? AND request_id=?',owner,d.task_request_id).first();
  if(!row?.result_json||!ledger)fail(404,'Không tìm thấy quyết định hoặc nhiệm vụ');
  const s=JSON.parse(row.result_json),steps=s.plan?.steps;
  if(s.audit?.goalHash!==d.goal_hash||!Array.isArray(steps)||steps.length!==1||steps[0].role!==d.role||steps[0].route.revision!==d.revision||['provider','model','connection'].some(k=>steps[0].route.primary?.[k]!==d.primary?.[k]))fail(409,'Nhiệm vụ khác đề xuất đã lưu');
  if(s.audit.taskRequestId&&s.audit.taskRequestId!==d.task_request_id)fail(409,'Quyết định đã gắn nhiệm vụ khác');
  const write=await q("UPDATE ai_decisions SET result_json=json_set(result_json,'$.audit.taskRequestId',?) WHERE owner_id=? AND request_id=? AND (json_extract(result_json,'$.audit.taskRequestId') IS NULL OR json_extract(result_json,'$.audit.taskRequestId')=?)",d.task_request_id,owner,d.request_id,d.task_request_id).run();if(!(write.meta?.changes??write.changes))fail(409,'Quyết định đã gắn nhiệm vụ khác');return {bound:true};
 }
 if(d.action==='ai_decision_bind'){
  if(!id(d.workflow_id))fail(400,'ID workflow không hợp lệ');
  const decision=await q('SELECT result_json,workflow_id FROM ai_decisions WHERE owner_id=? AND request_id=? AND expires_at>?',owner,d.request_id,now).first();
  const wf=await q('SELECT goal,plan_json FROM ai_workflows WHERE owner_id=? AND workflow_id=?',owner,d.workflow_id).first();
  if(!decision?.result_json||!wf)fail(404,'Không tìm thấy quyết định hoặc workflow');
  const snapshot=JSON.parse(decision.result_json),plan=JSON.parse(wf.plan_json);
  const goalHash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(['office.decision.goal.v2',owner,wf.goal])))),b=>b.toString(16).padStart(2,'0')).join('');
  if(snapshot.audit?.goalHash!==goalHash)fail(409,'Mục tiêu workflow đã thay đổi');
  if(!Array.isArray(snapshot.plan?.steps)||JSON.stringify(plan.map(x=>x.role))!==JSON.stringify(snapshot.plan.steps.map(x=>x.role))||plan.some((x,i)=>x.revision!==snapshot.plan.steps[i].route.revision||['provider','model','connection'].some(k=>x.primary[k]!==snapshot.plan.steps[i].route.primary?.[k])))fail(409,'Workflow khác đề xuất; không gắn quyết định cũ');
  if(decision.workflow_id&&decision.workflow_id!==d.workflow_id)fail(409,'Quyết định đã gắn workflow khác');
  const write=await q('UPDATE ai_decisions SET workflow_id=? WHERE owner_id=? AND request_id=? AND (workflow_id IS NULL OR workflow_id=?)',d.workflow_id,owner,d.request_id,d.workflow_id).run();if(!(write.meta?.changes??write.changes))fail(409,'Quyết định đã gắn workflow khác');return {bound:true};
 }
 if(d.action==='ai_decision_delete'){
  await q('DELETE FROM ai_decisions WHERE owner_id=? AND request_id=?',owner,d.request_id).run();return {deleted:true};
 }
 const project=d.project_id||'';
 if(project&&!id(project))fail(400,'Project không hợp lệ');
 if(project&&!(await q('SELECT id FROM projects WHERE owner_id=? AND id=?',owner,project).first()))fail(404,'Không tìm thấy project');
 if(!hex(d.fingerprint)||d.schema_version!=='office.p11.v2')fail(400,'Fingerprint hoặc schema không hợp lệ');
 if(d.action==='ai_decision_cache'){
  const r=await q("SELECT * FROM ai_decisions WHERE owner_id=? AND project_id=? AND fingerprint=? AND schema_version=? AND state='ready' AND created_at>? AND expires_at>? ORDER BY created_at DESC LIMIT 1",owner,project,d.fingerprint,d.schema_version,now-60,now).first();return {decision:r?view(r):null};
 }
 if(d.action==='ai_decision_reserve'){
  const r=await q("INSERT INTO ai_decisions(owner_id,request_id,project_id,fingerprint,schema_version,state,created_at,expires_at) SELECT ?,?,?,?,?,'analyzing',?,? WHERE (SELECT COUNT(*) FROM ai_decisions WHERE owner_id=? AND expires_at>?)<500 ON CONFLICT(owner_id,request_id) DO NOTHING RETURNING request_id",owner,d.request_id,project,d.fingerprint,d.schema_version,now,now+7*86400,owner,now).first();
  if(r)return {granted:true};
  const old=await q('SELECT * FROM ai_decisions WHERE owner_id=? AND request_id=?',owner,d.request_id).first();
  if(old&&(old.fingerprint!==d.fingerprint||old.project_id!==project))fail(409,'ID đã dùng cho phân tích khác');
  return {granted:false,decision:old&&old.expires_at>now?view(old):null};
 }
 if(d.action==='ai_decision_finish'){
  if(!['ready','needs_review','failed'].includes(d.state)||!d.result||typeof d.result!=='object'||Array.isArray(d.result)||d.result.protocol!=='office.p11.v2')fail(400,'Kết quả không hợp lệ');
  // Store only the canonical projected envelope; never arbitrary caller fields.
  const allowed=['protocol','decisionId','version','intent','confidence','alternatives','selectionReason','lead','support','plan','needsReview','warnings','metrics','lifecycle','analysisSource','audit'];
  if(Object.keys(d.result).some(k=>!allowed.includes(k)))fail(400,'Trường kết quả không hợp lệ');
  const body=JSON.stringify(d.result);if(new TextEncoder().encode(body).length>64000)fail(400,'Kết quả quá lớn');
  const r=await q("UPDATE ai_decisions SET state=?,result_json=? WHERE owner_id=? AND request_id=? AND fingerprint=? AND project_id=? AND schema_version=? AND state='analyzing' RETURNING request_id",d.state,body,owner,d.request_id,d.fingerprint,project,d.schema_version).first();
  if(!r)fail(409,'Quyết định không còn ở trạng thái ghi nhận');return {recorded:true};
 }
 fail(400,'Thao tác quyết định không hợp lệ');
}
