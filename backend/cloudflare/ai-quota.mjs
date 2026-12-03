// D1 owner is derived exclusively from the existing authenticated session.
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const uuid=x=>typeof x==='string'&&/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/.test(x);
function fail(status,message){throw Object.assign(new Error(message),{status})}
export async function aiQuota(db,owner,d,now=Math.floor(Date.now()/1000)){
 if(!uuid(owner))fail(401,'Cần đăng nhập');
 const q=(sql,...args)=>db.prepare(sql).bind(...args);
 // Conservative fixed request-count limits; two provider attempts reserved per request.
 // Keep reservations even after failure, including ambiguous completion.
 const ownCap=6,totalCap=24,cutoff=now-86400;
 if(d.action==='ai_quota_status'){
  const row=await q('SELECT COALESCE(SUM(CASE WHEN owner_id=? THEN reserved ELSE 0 END),0) AS own, COALESCE(SUM(reserved),0) AS total FROM ai_request_ledger WHERE created_at>?',owner,cutoff).first();
  return {own:row.own,ownCap,total:row.total,totalCap,windowSeconds:86400};
 }
 if(!uuid(d.request_id))fail(400,'ID yêu cầu không hợp lệ');
 if(d.action==='ai_quota_get'){
  const row=await q('SELECT status FROM ai_request_ledger WHERE owner_id=? AND request_id=?',owner,d.request_id).first();
  return {status:row?.status||'unknown'};
 }
 if(!hex(d.fingerprint)||!hex(d.lease))fail(400,'Reservation không hợp lệ');
 if(d.action==='ai_quota_reserve'){
  // One conditional atomic write, never authorize an existing reservation on retry.
  const row=await q("INSERT INTO ai_request_ledger(owner_id,request_id,fingerprint,lease,created_at,reserved,status) SELECT ?,?,?,?,?,2,'reserved' WHERE (SELECT COALESCE(SUM(reserved),0) FROM ai_request_ledger WHERE owner_id=? AND created_at>?)<=? AND (SELECT COALESCE(SUM(reserved),0) FROM ai_request_ledger WHERE created_at>?)<=? ON CONFLICT(owner_id,request_id) DO NOTHING RETURNING status",owner,d.request_id,d.fingerprint,d.lease,now,owner,cutoff,ownCap-2,cutoff,totalCap-2).first();
  if(row)return {granted:true,status:row.status};
  const existing=await q('SELECT status,fingerprint FROM ai_request_ledger WHERE owner_id=? AND request_id=?',owner,d.request_id).first();
  if(existing&&existing.fingerprint!==d.fingerprint)fail(409,'ID yêu cầu đã dùng cho nội dung khác');
  return {granted:false,status:existing?.status||'quota_exhausted'};
 }
 if(d.action==='ai_quota_finish'){
  if(!['completed','paused','failed','review'].includes(d.status))fail(400,'Trạng thái không hợp lệ');
  const row=await q("UPDATE ai_request_ledger SET status=? WHERE owner_id=? AND request_id=? AND fingerprint=? AND lease=? AND status='reserved' RETURNING status",d.status,owner,d.request_id,d.fingerprint,d.lease).first();
  if(!row)fail(409,'Reservation không còn hợp lệ');
  return {status:row.status};
 }
 fail(400,'Thao tác quota không hợp lệ');
}
