import {deviceAction} from './devices.mjs';
import {aiQuota} from './ai-quota.mjs';
const json=(value,status=200)=>Response.json(value,{status,headers:{'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}});
const fail=(status,message)=>{throw {status,message}};
const validId=x=>typeof x==='string'&&/^[a-f0-9-]{36}$/.test(x);
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const userView=u=>({id:u.id,email:u.email});
const project=r=>({...JSON.parse(r.payload),id:r.id,revision:r.revision,created_at:r.created_at,updated_at:r.updated_at});
const decode=s=>Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')+'='.repeat((4-s.length%4)%4)),c=>c.charCodeAt(0));
const jwksCache=new Map();
// Public, issuer-pinned emergency cache. Expires strictly after six hours.
const OUTAGE_SNAPSHOT={"issuer":"https://oidc.vercel.com/hope-1091","source":"https://oidc.vercel.com/hope-1091/.well-known/jwks","notBefore":1796115600,"expiresAt":1796137200,"keys":[{"kty":"RSA","n":"nKs4FyU8v2eAjTI6G55lcla1POIARYRDV84dYQ74V7g-c_CjT-3t8jV0kdyntWKfSIjDw8HnlOOIYE3kXcpvNGA9Shx6DUqpqxP5bx6JQN_GogAzsOqmcWzr71-rkoRbbBCwVlEydsSUfQAITTxDg9t5iRnZfIOHu8Yy9aIv9L_eILqWNrWblilDdUj1qlJz5ekxnGFGkQ2ld1IMpeXQmpdxb7OoqXOy8lO1jIlkGtixLb278siSKyx8nZFOWCKX1lC9gr83Zg6LqRWau0UpaZxphyA4mqUaSItkBtphNKr0V_JZeZ-ktGHda9Pvyxzxj_Uvp5fPGRuO4_4VNWzNoQ","e":"AQAB","kid":"mrk-4302ec1b670f48a98ad61dade4a23be7","use":"sig","alg":"RS256"},{"kty":"RSA","n":"ykCYF2a9BD36fGCK0O4TAYTE-wv2ZvE89BBEUJDgfIx02r6b_pAi9-95fV1I2Vdi56WCtWEGZfkQeH5k136NH5x1ZLSToGP5mvvOWH5Dehi6R9UAygVhfB6qNqTYfcvHDYP5pXmcTBp1qseVH5nIIjR_vGLHiu11f1FLM2DQynrLr6o5IpsgbbVSC51x-ce0tHc3Lo_PXVgSSRh_d_UDbZJIMj8SzvBuon1AeHDrtuwfug4WeCxmFsEAGpaXMjmmxEojNxIgWyEiqa-fezVTuPDmmxv28cJsJEoGDZbZiAuTXu7RlYiJNeC50XjJ5JsgFSh55QfK7NTPIsCe5Lx4kw","e":"AQAB","kid":"c0fdbe68-8811-47a0-8cd4-6b7a2ffbc905","use":"sig","alg":"RS256"}]};
export function outageKeys(iss,now,snapshot=OUTAGE_SNAPSHOT){return iss===snapshot.issuer&&Number.isSafeInteger(now)&&now>=snapshot.notBefore&&now<snapshot.expiresAt&&snapshot.expiresAt-snapshot.notBefore<=21600?snapshot.keys:null;}
async function authorized(req,env){
 let phase='parse';
 try{
  const header=req.headers.get('Authorization')||'';
  if(!header.startsWith('Bearer ')||header.length>12000)return 'missing';
  const parts=header.slice(7).split('.');if(parts.length!==3||!parts.every(p=>/^[A-Za-z0-9_-]+$/.test(p)))return 'format';
  const [a,b,c]=parts,parse=s=>JSON.parse(new TextDecoder().decode(decode(s))),h=parse(a),p=parse(b),now=Math.floor(Date.now()/1000);
  const issuers=['https://oidc.vercel.com/hope-1091','https://oidc.vercel.com'];const iss=p.iss;if(!issuers.includes(iss))return 'issuer';
  if(h.alg!=='RS256'||typeof h.kid!=='string')return 'algorithm';
  if(p.aud!=='https://vercel.com/hope-1091')return 'audience';
  if(p.sub!=='owner:hope-1091:project:ai-writing-office:environment:preview')return 'subject';
  if(p.owner_id!=='team_cDwNiFXDx3DH7rwCumJBDIFz')return 'owner';
  if(p.project_id!=='prj_mWPPq0uKhE0ku4H43NXEksHrl8Nt')return 'project';
  if(p.environment!=='preview')return 'environment';
  // Vercel OIDC reference (updated 2026-09-17): Function tokens last two hours.
  // Accept only signed, scoped tokens; never accept an expired token.
  if(!Number.isSafeInteger(p.exp)||!Number.isSafeInteger(p.iat)||!Number.isSafeInteger(p.nbf))return 'lifetime_format';
  if(p.exp<=now)return 'expired';
  if(p.iat>now+30||p.nbf>now+30)return 'not_yet_valid';
  if(p.exp<=p.iat||p.nbf>=p.exp||p.exp-p.iat>7200)return 'lifetime_span';
  phase='jwks_fetch';
  let cached=jwksCache.get(iss);
  if(!cached||cached.expires<now||!cached.keys.some(x=>x.kid===h.kid)){
   let r;
   try{r=await fetch(iss+'/.well-known/jwks',{redirect:'error',headers:{Accept:'application/json','User-Agent':'AI-Writing-Office/0.21.3'},signal:AbortSignal.timeout(8000)})}catch{
    const fallback=outageKeys(iss,now);
    if(!fallback)return 'jwks_fetch_error';
    cached={keys:fallback,expires:now,source:'outage_snapshot'};
   }
   if(r){
    if(!r.ok){
     if(r.status<500)return 'jwks_http';
     const fallback=outageKeys(iss,now);if(!fallback)return 'jwks_http';
     cached={keys:fallback,expires:now,source:'outage_snapshot'};
    }else{
     phase='jwks_parse';
     const body=await r.json();if(!Array.isArray(body.keys))return 'jwks_format';
     cached={keys:body.keys,expires:now+300,source:'live'};jwksCache.set(iss,cached)
    }
   }
  }
  phase='key_lookup';
  const jwk=cached.keys.find(x=>x.kid===h.kid&&x.kty==='RSA'&&(!x.alg||x.alg==='RS256')&&(!x.use||x.use==='sig'));if(!jwk)return 'key';
  phase='key_import';
  const key=await crypto.subtle.importKey('jwk',jwk,{name:'RSASSA-PKCS1-v1_5',hash:'SHA-256'},false,['verify']);
  phase='signature_verify';
  return await crypto.subtle.verify('RSASSA-PKCS1-v1_5',key,decode(c),new TextEncoder().encode(a+'.'+b))?'ok':'signature';
 }catch{return phase+'_error'}
}
async function dispatch(d,db){
 const q=(sql,...args)=>db.prepare(sql).bind(...args);
 const now=Math.floor(Date.now()/1000),action=d.action;
 if(action==='health'){await q('SELECT 1 FROM projects LIMIT 1').all();return {configured:true,version:'0.21.3',provider:'cloudflare-d1'}}
 if(action==='rate'){
  if(!Array.isArray(d.keys)||d.keys.length!==2||!d.keys.every(hex))fail(400,'Invalid limit keys');
  const window=Math.floor(now/900);
  for(let i=0;i<2;i++){const row=await q('INSERT INTO rate_limits(key,window,count) VALUES(?,?,1) ON CONFLICT(key) DO UPDATE SET count=CASE WHEN window=excluded.window THEN count+1 ELSE 1 END,window=excluded.window RETURNING count',d.keys[i],window).first();if(row.count>(i===0?8:30))fail(429,'Quá nhiều yêu cầu, thử lại sau 15 phút');}
  await q('DELETE FROM rate_limits WHERE window<?',window-4).run();return {ok:true};
 }
 // Legacy password/session issuance is retired; no replacement OAuth route in this preview worker.
 if(['lookup','register','issue','google_login'].includes(action))fail(403,'Account issuance unavailable in this worker');
 if(['device_redeem','device_heartbeat','device_disconnect'].includes(action))return deviceAction(db,null,d,now);
 if(!hex(d.token_hash))fail(401,'Cần đăng nhập');
 if(action==='logout'){await q('DELETE FROM sessions WHERE token_hash=?',d.token_hash).run();return {ok:true}}
 const u=await q('SELECT u.id,u.email FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=? AND s.expires>?',d.token_hash,now).first();
 if(!u)fail(401,'Cần đăng nhập');const owner=u.id;
 if(action==='status')return {user:userView(u),configured:true};
 if(['device_begin','device_list','device_revoke'].includes(action))return deviceAction(db,owner,d,now);
 if(['ai_quota_status','ai_quota_get','ai_quota_reserve','ai_quota_finish','ai_task_list','ai_task_get','ai_task_reserve','ai_task_finish','ai_task_decide','ai_task_overview'].includes(action))return aiQuota(db,owner,d,now,env);
 if(action==='list'){const rows=await q("SELECT id,json_extract(payload,'$.topic') topic,json_extract(payload,'$.kind') kind,json_extract(payload,'$.status') status,revision,updated_at FROM projects WHERE owner_id=? ORDER BY updated_at DESC LIMIT 100",owner).all();return {projects:rows.results}}
 if(action==='create'){
  const r=await q('INSERT INTO projects(id,owner_id,payload) SELECT ?,?,? WHERE (SELECT count(*) FROM projects WHERE owner_id=?)<100 RETURNING *',crypto.randomUUID(),owner,JSON.stringify(d.project),owner).first();
  if(!r)fail(409,'Đạt giới hạn 100 dự án');return {project:project(r)}
 }
 if(!validId(d.id))fail(400,'ID không hợp lệ');
 const p=await q('SELECT * FROM projects WHERE id=? AND owner_id=?',d.id,owner).first();if(!p)fail(404,'Không tìm thấy dự án');
 if(action==='get')return {project:project(p)};
 if(action==='history')return {revisions:(await q('SELECT revision,created_at FROM revisions WHERE project_id=? ORDER BY revision DESC LIMIT 100',p.id).all()).results};
 if(action==='version'){const r=await q('SELECT payload,revision,created_at FROM revisions WHERE project_id=? AND revision=?',p.id,d.revision).first();if(!r)fail(404,'Không tìm thấy phiên bản');return {snapshot:{...JSON.parse(r.payload),id:p.id,revision:r.revision,created_at:r.created_at}}}
 if(!Number.isInteger(d.revision)||d.revision!==p.revision)fail(409,'Phiên bản đã thay đổi; không ghi đè');
 if(action==='delete'){const r=await q('DELETE FROM projects WHERE id=? AND owner_id=? AND revision=?',p.id,owner,p.revision).run();if(r.meta.changes!==1)fail(409,'Phiên bản đã thay đổi');return {ok:true}}
 if(p.revision>=1000)fail(409,'Đạt giới hạn 1000 phiên bản');
 let payload=JSON.parse(p.payload);
 if(action==='save'||action==='run_result')payload=d.project;
 else if(action==='approve'||action==='reject'){if(payload.status!=='awaiting_approval')fail(409,'Bản thảo chưa sẵn sàng để duyệt');payload.status=action==='approve'?'approved':'rejected'}
 else fail(400,'Thao tác không hợp lệ');
 const r=await q("UPDATE projects SET payload=?,revision=revision+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=? AND owner_id=? AND revision=? RETURNING *",JSON.stringify(payload),p.id,owner,p.revision).first();
 if(!r)fail(409,'Phiên bản đã thay đổi; không ghi đè');return {project:project(r)}
}
// Enforce the limit before buffering/decoding the complete request.
async function boundedJSON(req,limit=600000){
 const length=req.headers.get('Content-Length');
 if(length!==null&&(!/^\d+$/.test(length)||!Number.isSafeInteger(Number(length))))fail(400,'Invalid content length');
 if(length!==null&&Number(length)>limit)fail(413,'Too large');
 if(!req.body)fail(400,'Invalid JSON');
 const reader=req.body.getReader(),parts=[];let total=0;
 try{
  while(true){const {done,value}=await reader.read();if(done)break;total+=value.byteLength;
   if(total>limit){await reader.cancel();fail(413,'Too large')}parts.push(value)}
 }finally{reader.releaseLock()}
 if(length!==null&&total!==Number(length))fail(400,'Invalid content length');
 const body=new Uint8Array(total);let offset=0;for(const part of parts){body.set(part,offset);offset+=part.byteLength}
 let d;try{d=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(body))}catch{fail(400,'Invalid JSON')}
 if(!d||typeof d!=='object'||Array.isArray(d)||typeof d.action!=='string'||d.action.length>64)fail(400,'Invalid JSON');
 return d;
}
export default {async fetch(req,env){
 try{if(new URL(req.url).pathname==='/health'&&req.method==='GET'){await env.DB.prepare('SELECT 1 FROM projects LIMIT 1').all();return json({ok:true,version:'0.21.3',provider:'d1'})}if(new URL(req.url).pathname!=='/internal'||req.method!=='POST')return json({error:'Not found'},404);
 const verification=await authorized(req,env);if(verification!=='ok')return json({error:'Forbidden',verification},403);
 if(req.headers.get('Content-Type')?.split(';')[0].trim().toLowerCase()!=='application/json')return json({error:'JSON required'},415);
 const d=await boundedJSON(req);
 return json(await dispatch(d,env.DB));
 }catch(e){return json({error:e.status?e.message:'Cloud database error'},e.status||500)}
}};
