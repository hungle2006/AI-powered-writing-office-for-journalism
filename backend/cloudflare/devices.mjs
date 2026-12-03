// No content transfer, filesystem commands, or account access through device credentials.
const hex=v=>typeof v==='string'&&/^[a-f0-9]{64}$/.test(v);
const uuid=v=>typeof v==='string'&&/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/.test(v);
function fail(status,message){throw Object.assign(new Error(message),{status})}
export async function deviceAction(db,owner,d,now=Math.floor(Date.now()/1000)){
 const q=(s,...a)=>db.prepare(s).bind(...a);
 if(d.action==='device_redeem'){
  if(!hex(d.code_hash)||!hex(d.token_hash))fail(400,'Mã ghép nối không hợp lệ');
  const row=await q("UPDATE hybrid_devices SET state='active',code_hash=NULL,code_expires=NULL,token_hash=?,token_expires=?,last_seen=? WHERE code_hash=? AND state='pending' AND code_expires>? RETURNING id,label,token_expires",d.token_hash,now+604800,now,d.code_hash,now).first();
  if(!row)fail(401,'Mã đã dùng hoặc hết hạn');return {device:row};
 }
 if(d.action==='device_heartbeat'||d.action==='device_disconnect'){
  if(!hex(d.device_token_hash))fail(401,'Thiết bị chưa ghép nối');
  if(d.action==='device_disconnect'){
   const row=await q("UPDATE hybrid_devices SET state='revoked',token_hash=NULL,token_expires=NULL WHERE token_hash=? AND state='active' AND token_expires>? RETURNING id",d.device_token_hash,now).first();
   if(!row)fail(401,'Thiết bị chưa ghép nối');return {ok:true};
  }
  if(!['idle','busy','paused'].includes(d.activity))fail(400,'Trạng thái không hợp lệ');
  const row=await q("UPDATE hybrid_devices SET last_seen=?,activity=? WHERE token_hash=? AND state='active' AND token_expires>? RETURNING id,label,last_seen,activity,token_expires",now,d.activity,d.device_token_hash,now).first();
  if(!row)fail(401,'Thiết bị hết hạn hoặc đã bị thu hồi');return {device:row};
 }
 if(!uuid(owner))fail(401,'Cần đăng nhập');
 if(d.action==='device_begin'){
  if(!uuid(d.id)||!hex(d.code_hash)||typeof d.label!=='string'||!d.label.trim()||d.label.length>60)fail(400,'Thiết bị không hợp lệ');
  // Bound active pairs and creation frequency. No reset of another owner's device.
  const row=await q("INSERT INTO hybrid_devices(id,owner_id,label,state,code_hash,code_expires,created_at) SELECT ?,?,?,'pending',?,?,? WHERE (SELECT count(*) FROM hybrid_devices WHERE owner_id=? AND ((state='active' AND token_expires>?) OR (state='pending' AND code_expires>?)))<5 AND (SELECT count(*) FROM hybrid_devices WHERE owner_id=? AND created_at>?)<12 RETURNING id,label,code_expires",d.id,owner,d.label.trim(),d.code_hash,now+600,now,owner,now,now,owner,now-86400).first();
  if(!row)fail(429,'Đạt giới hạn thiết bị hoặc ghép nối');return {device:row};
 }
 if(d.action==='device_list'){
  const rows=await q("SELECT id,label,state,code_expires,token_expires,last_seen,activity FROM hybrid_devices WHERE owner_id=? ORDER BY created_at DESC LIMIT 50",owner).all();
  return {devices:rows.results.map(x=>({...x,online:x.state==='active'&&x.token_expires>now&&x.last_seen!==null&&x.last_seen>now-120,expired:x.state==='pending'?x.code_expires<=now:x.state==='active'?x.token_expires<=now:false}))};
 }
 if(d.action==='device_revoke'){
  if(!uuid(d.id))fail(400,'ID không hợp lệ');
  const row=await q("UPDATE hybrid_devices SET state='revoked',code_hash=NULL,code_expires=NULL,token_hash=NULL,token_expires=NULL WHERE id=? AND owner_id=? RETURNING id",d.id,owner).first();
  if(!row)fail(404,'Không tìm thấy thiết bị');return {ok:true};
 }
 fail(400,'Thao tác thiết bị không hợp lệ');
}
