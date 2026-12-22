import {githubPolicy,githubOwner,githubLoginReady,issueGitHubSession,readGitHubSession} from './github-owner-login.mjs';
import {decisionAction} from './ai-decisions.mjs';
import {deviceAction} from './devices.mjs';
import {aiQuota} from './ai-quota.mjs';
import {vaultAction} from './ai-vault.mjs';
import {workflowAction} from './ai-workflows.mjs';
import {backgroundScope,runImmediateStatisticsWake,runScheduledWake} from './workflow-wake.mjs';
import {providerAdmission} from './ai-provider-admission.mjs';
import {researchRunnerJournal} from './research-runner-journal.mjs';
// Recovered serving Google/HMAC contract; candidate only. Explicit environment configuration required.
const json=(value,status=200)=>Response.json(value,{status,headers:{'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'}});
const fail=(status,message)=>{throw {status,message}};
const validId=x=>typeof x==='string'&&/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/.test(x);
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const userView=u=>({id:u.id,email:u.email});
const project=r=>({...JSON.parse(r.payload),id:r.id,revision:r.revision,created_at:r.created_at,updated_at:r.updated_at});
const decode=s=>Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')+'='.repeat((4-s.length%4)%4)),c=>c.charCodeAt(0));
const jwksCache=new Map();
// Public, issuer-pinned emergency cache. Expires strictly after six hours.
const OUTAGE_SNAPSHOT={"issuer":"https://oidc.vercel.com/hope-1091","source":"https://oidc.vercel.com/hope-1091/.well-known/jwks","notBefore":1796139300,"expiresAt":1796160900,"keys":[{"kty":"RSA","n":"nKs4FyU8v2eAjTI6G55lcla1POIARYRDV84dYQ74V7g-c_CjT-3t8jV0kdyntWKfSIjDw8HnlOOIYE3kXcpvNGA9Shx6DUqpqxP5bx6JQN_GogAzsOqmcWzr71-rkoRbbBCwVlEydsSUfQAITTxDg9t5iRnZfIOHu8Yy9aIv9L_eILqWNrWblilDdUj1qlJz5ekxnGFGkQ2ld1IMpeXQmpdxb7OoqXOy8lO1jIlkGtixLb278siSKyx8nZFOWCKX1lC9gr83Zg6LqRWau0UpaZxphyA4mqUaSItkBtphNKr0V_JZeZ-ktGHda9Pvyxzxj_Uvp5fPGRuO4_4VNWzNoQ","e":"AQAB","kid":"mrk-4302ec1b670f48a98ad61dade4a23be7","use":"sig","alg":"RS256"},{"kty":"RSA","n":"ykCYF2a9BD36fGCK0O4TAYTE-wv2ZvE89BBEUJDgfIx02r6b_pAi9-95fV1I2Vdi56WCtWEGZfkQeH5k136NH5x1ZLSToGP5mvvOWH5Dehi6R9UAygVhfB6qNqTYfcvHDYP5pXmcTBp1qseVH5nIIjR_vGLHiu11f1FLM2DQynrLr6o5IpsgbbVSC51x-ce0tHc3Lo_PXVgSSRh_d_UDbZJIMj8SzvBuon1AeHDrtuwfug4WeCxmFsEAGpaXMjmmxEojNxIgWyEiqa-fezVTuPDmmxv28cJsJEoGDZbZiAuTXu7RlYiJNeC50XjJ5JsgFSh55QfK7NTPIsCe5Lx4kw","e":"AQAB","alg":"RS256","use":"sig","kid":"c0fdbe68-8811-47a0-8cd4-6b7a2ffbc905"}]};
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
  if(!['production','preview'].includes(env.OFFICE_AUTH_ENV)||p.environment!==env.OFFICE_AUTH_ENV)return 'environment';
  if(p.sub!=='owner:hope-1091:project:ai-writing-office:environment:'+p.environment)return 'subject';
  if(p.owner_id!=='team_cDwNiFXDx3DH7rwCumJBDIFz')return 'owner';
  if(p.project_id!=='prj_mWPPq0uKhE0ku4H43NXEksHrl8Nt')return 'project';
  // Vercel OIDC reference (updated 2026-09-17): Function tokens last two hours.
  // Accept only signed, scoped tokens; never accept an expired token.
  if(!Number.isSafeInteger(p.exp)||!Number.isSafeInteger(p.iat)||!Number.isSafeInteger(p.nbf))return 'lifetime_format';
  if(p.exp<=now)return 'expired';
  if(p.iat>now+30||p.nbf>now+30)return 'not_yet_valid';
  if(p.exp<=p.iat||p.nbf>=p.exp||p.exp-p.iat>7200)return 'lifetime_span';
  phase='jwks_fetch';
  let cached=jwksCache.get(iss);
  if(!cached||cached.expires<now||!cached.keys.some(x=>x.kid===h.kid)){
   // Fetch only the exact issuer JWKS URL so a team-scoped issuer never caches global keys under its issuer key.
   const urls=[iss+'/.well-known/jwks'];
   let temporaryFailure=false;
   for(const url of urls){
    let r;const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),4000);
    try{r=await fetch(url,{redirect:'error',headers:{Accept:'application/json'},signal:controller.signal});}
    catch{temporaryFailure=true;continue}
    finally{clearTimeout(timer)}
    if(!r.ok){if(r.status<500)return 'jwks_http';temporaryFailure=true;continue}
    phase='jwks_parse';let body;try{body=await r.json()}catch{return 'jwks_parse_error'}
    if(!Array.isArray(body.keys)||!body.keys.length)return 'jwks_format';
    cached={keys:body.keys,expires:now+300,source:'live'};jwksCache.set(iss,cached);temporaryFailure=false;break;
   }
   if(temporaryFailure){
    // A previously retrieved live key set is usable only for a bounded outage window,
    // and only if it already contains this key. Otherwise use the time-limited issuer snapshot.
    const old=jwksCache.get(iss);
    const fallback=old&&old.source==='live'&&now<old.expires+21600&&old.keys.some(x=>x.kid===h.kid)?old.keys:outageKeys(iss,now);
    if(!fallback)return 'jwks_fetch_error';
    cached={keys:fallback,expires:now,source:'outage_snapshot'};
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

const hmacContext=env=>['production','preview'].includes(env.OFFICE_AUTH_ENV)?'ai-writing-office:'+env.OFFICE_AUTH_ENV+':v1':null;
const encoder=new TextEncoder();
const toHex=buf=>Array.from(new Uint8Array(buf),b=>b.toString(16).padStart(2,'0')).join('');
const fromHex=s=>Uint8Array.from(s.match(/../g),b=>parseInt(b,16));
export async function verifyHmac(req,env,raw,now=Math.floor(Date.now()/1000)){
 const secret=env.OFFICE_HMAC_KEY_V1,context=hmacContext(env);
 if(!context)return 'hmac_unconfigured';
 if(typeof secret!=='string'||!/^[a-f0-9]{64}$/.test(secret))return 'hmac_unconfigured';
 const stamp=req.headers.get('X-Office-Timestamp')||'',nonce=req.headers.get('X-Office-Nonce')||'',sig=req.headers.get('X-Office-Signature')||'';
 if(!/^[0-9]{10}$/.test(stamp)||!/^[a-f0-9]{32}$/.test(nonce)||!hex(sig))return 'hmac_format';
 const ts=Number(stamp);
 if(!Number.isSafeInteger(now)||Math.abs(now-ts)>60)return 'hmac_expired';
 const bodyHash=toHex(await crypto.subtle.digest('SHA-256',raw));
 const message=[context,'POST','/internal',stamp,nonce,bodyHash].join('\n');
 const key=await crypto.subtle.importKey('raw',fromHex(secret),{name:'HMAC',hash:'SHA-256'},false,['verify']);
 if(!await crypto.subtle.verify('HMAC',key,fromHex(sig),encoder.encode(message)))return 'hmac_signature';
 // Atomic unique insert; never dispatch twice for one signed nonce, even across Worker isolates.
 const [,ins]=await env.DB.batch([
  env.DB.prepare('DELETE FROM office_hmac_nonces WHERE expires < ?').bind(now),
  env.DB.prepare('INSERT INTO office_hmac_nonces(nonce,expires) VALUES(?,?) ON CONFLICT(nonce) DO NOTHING RETURNING nonce').bind(nonce,ts+120)
 ]);
 return ins.results?.[0]?'ok':'hmac_replay';
}


// Legacy task history is read-only. All new inference must use account gateway.
async function agentDispatch(d,env,ctx,owner,now){
 const q=(sql,...args)=>env.DB.prepare(sql).bind(...args);
 if(d.action==='agent_status'||d.action==='agent_list'){
  const tasks=(await q("SELECT id,prompt,provider,state,model,created_at,updated_at FROM office_agent_tasks WHERE owner_id=? ORDER BY created_at DESC LIMIT 30",owner).all()).results;
  return {providers:{workers_ai:false,openai:false},tasks,execution:'legacy-read-only'};
 }
 if(d.action==='agent_get'){
  if(!validId(d.id))fail(400,'ID không hợp lệ');
  const task=await q('SELECT id,prompt,provider,state,output,error,model,created_at,updated_at FROM office_agent_tasks WHERE id=? AND owner_id=?',d.id,owner).first();
  if(!task)fail(404,'Không tìm thấy nhiệm vụ');
  return {task,events:(await q('SELECT state,created_at FROM office_agent_events WHERE task_id=? ORDER BY event_id',task.id).all()).results};
 }
 fail(403,'Luồng Agent cũ chỉ đọc');
}
function allowedEmail(env,email){
 const entries=typeof env.OFFICE_GOOGLE_ALLOWED_EMAILS==='string'?env.OFFICE_GOOGLE_ALLOWED_EMAILS.split(',').map(x=>x.trim()).filter(Boolean):[];
 return entries.length>0&&entries.length<=20&&typeof email==='string'&&entries.includes(email);
}
export async function dispatch(d,db,env,ctx){
 const q=(sql,...args)=>db.prepare(sql).bind(...args);
 const now=Math.floor(Date.now()/1000),action=d.action;
 if(action==='health'){await q('SELECT 1 FROM projects LIMIT 1').all();return {configured:true,version:'1.0-rc-google',provider:'cloudflare-d1'}}
 if(action==='google_login'){
  if(!allowedEmail(env,d.email)||typeof d.sub!=='string'||!/^[A-Za-z0-9_-]{1,255}$/.test(d.sub)||!hex(d.token_hash))fail(403,'Tài khoản không được phép');
  // Only the authenticated production gateway may assert a Google identity.
  await q('INSERT INTO users(id,email,password_hash) VALUES(?,?,?) ON CONFLICT(email) DO NOTHING',crypto.randomUUID(),d.email,'GOOGLE_ONLY').run();
  const u=await q('SELECT id,email FROM users WHERE email=?',d.email).first();
  if(!u)fail(403,'Tài khoản không được phép');
  await q('INSERT INTO office_google_accounts(user_id,google_sub) VALUES(?,?) ON CONFLICT(user_id) DO NOTHING',u.id,d.sub).run();
  const linked=await q('SELECT google_sub FROM office_google_accounts WHERE user_id=?',u.id).first();
  if(!linked||linked.google_sub!==d.sub)fail(403,'Danh tính Google không khớp');
  await db.batch([q('DELETE FROM office_google_sessions WHERE expires<=?',now),q('INSERT INTO office_google_sessions(token_hash,user_id,expires) VALUES(?,?,?)',d.token_hash,u.id,now+604800)]);
  return {user:userView(u)};
 }
 if(action==='github_login_ready'){
  const policy=githubPolicy(env);
  return {ready:await githubLoginReady(q,policy,email=>allowedEmail(env,email))};
 }
 if(action==='github_login'){
  const policy=githubPolicy(env);
  if(!policy||!hex(d.token_hash)||d.github_id!==policy.githubId||Object.keys(d).some(k=>!['action','github_id','token_hash'].includes(k)))fail(403,'Tài khoản GitHub không được phép');
  const owner=await githubOwner(q,policy,email=>allowedEmail(env,email));
  if(!owner)fail(403,'Không có tài khoản Cloud đã liên kết');
  await issueGitHubSession(q,db,owner,policy,d.token_hash,now);
  return {user:userView(owner)};
 }
 if(['rate','lookup','register','issue','login','signup'].includes(action))fail(403,'Chỉ đăng nhập bằng Google');
 if(['device_redeem','device_heartbeat','device_disconnect'].includes(action))return deviceAction(db,null,d,now);
 if(action==='harness_background_scope'&&d.token_hash===undefined)return backgroundScope(db,env,d,now,project);
 if(!hex(d.token_hash))fail(401,'Cần đăng nhập Google');
 if(action==='logout'){
  await q('DELETE FROM office_google_sessions WHERE token_hash=?',d.token_hash).run();
  // A Google-only installation may not have the optional GitHub session migration.
  // Always revoke both providers when the table exists; ignore only the missing
  // optional table while GitHub login is disabled, never a general DB failure.
  try { await q('DELETE FROM office_github_sessions WHERE token_hash=?',d.token_hash).run(); }
  catch (error) {
   if (githubPolicy(env) || !/no such table: office_github_sessions/i.test(String(error?.message||error))) throw error;
  }
  return {ok:true};
 }
 const u=await q('SELECT u.id,u.email FROM office_google_sessions s JOIN users u ON u.id=s.user_id JOIN office_google_accounts g ON g.user_id=u.id WHERE s.token_hash=? AND s.expires>? ',d.token_hash,now).first()
  || await readGitHubSession(q,githubPolicy(env),d.token_hash,now);
 if(!u||!allowedEmail(env,u.email))fail(401,'Cần đăng nhập Google');const owner=u.id;
 if(action==='status')return {user:userView(u),configured:true};
 if(['device_begin','device_list','device_revoke'].includes(action))return deviceAction(db,owner,d,now);
 if(action==='ncbi_pmc_lease_claim'||action==='ncbi_pmc_lease_finish'){
  if(env.OFFICE_NCBI_PMC_FULLTEXT_ENABLED!=='1')fail(503,'Chưa bật giới hạn tải NCBI PMC');
  if(d.expected_owner!==owner||!Object.keys(d).every(k=>['action','token_hash','expected_owner','nonce'].includes(k))
      ||typeof d.nonce!=='string'||!(/^[0-9a-f]{32}$/).test(d.nonce))fail(409,'Yêu cầu NCBI PMC không hợp lệ');
  if(action==='ncbi_pmc_lease_claim'){
   // A lost response holds the provider slot beyond the Vercel function cap (180s).
   const row=await q(`INSERT INTO office_ncbi_pmc_lease(slot,owner_id,nonce,available_at) VALUES(1,?,?,?)
    ON CONFLICT(slot) DO UPDATE SET owner_id=excluded.owner_id,nonce=excluded.nonce,available_at=excluded.available_at
    WHERE office_ncbi_pmc_lease.available_at<=? RETURNING slot`,owner,d.nonce,now+190,now).first();
   return {claimed:!!row};
  }
  // Keep spacing between requests, and never let an old release unlock a new lease.
  const row=await q(`UPDATE office_ncbi_pmc_lease SET available_at=?
    WHERE slot=1 AND owner_id=? AND nonce=? AND available_at>? RETURNING slot`,now+1,owner,d.nonce,now).first();
  return {released:!!row};
 }
 if(action==='browser_run_arxiv_claim'||action==='browser_run_arxiv_finish'){
  if(env.OFFICE_BROWSER_RUN_ARXIV_ENABLED!=='1')fail(503,'Chưa bật Browser Run');
  if(d.expected_owner!==owner||!Object.keys(d).every(k=>['action','token_hash','expected_owner','nonce'].includes(k))
      ||typeof d.nonce!=='string'||!(/^[0-9a-f]{32}$/).test(d.nonce))fail(409,'Yêu cầu Browser Run không hợp lệ');
  if(action==='browser_run_arxiv_claim'){
   const day=Math.floor(now/86400);
   const row=await q(`INSERT INTO office_browser_run_arxiv_lease(slot,owner_id,nonce,available_at,utc_day,calls) VALUES(1,?,?,?,?,1)
     ON CONFLICT(slot) DO UPDATE SET owner_id=excluded.owner_id,nonce=excluded.nonce,available_at=excluded.available_at,
       utc_day=excluded.utc_day,calls=CASE WHEN utc_day=excluded.utc_day THEN calls+1 ELSE 1 END
     WHERE office_browser_run_arxiv_lease.available_at<=? AND (office_browser_run_arxiv_lease.utc_day<>? OR office_browser_run_arxiv_lease.calls<20) RETURNING slot`,
     owner,d.nonce,now+200,day,now,day).first();
   return {claimed:!!row};
  }
  const row=await q(`UPDATE office_browser_run_arxiv_lease SET available_at=?
    WHERE slot=1 AND owner_id=? AND nonce=? AND available_at>? RETURNING slot`,now+15,owner,d.nonce,now).first();
  return {released:!!row};
 }
 if(action==='research_runner_claim'){
  if(d.expected_owner!==owner||Object.keys(d).length!==3)fail(409,'Cần xác nhận đúng tài khoản runner');
  // Atomic per-owner cooldown; the only stored fields are owner and expiry.
  const row=await q(`INSERT INTO research_runner_claims(owner_id,expires_at) VALUES(?,?)
   ON CONFLICT(owner_id) DO UPDATE SET expires_at=excluded.expires_at
   WHERE research_runner_claims.expires_at<=? RETURNING expires_at`,owner,now+1800,now).first();
  return {claimed:!!row};
 }
 if(['research_runner_checkpoint_get','research_runner_checkpoint_claim','research_runner_checkpoint_finish','research_runner_checkpoint_recover','research_runner_checkpoint_cancel_claim'].includes(action))return researchRunnerJournal(db,env,owner,d,now);
 if(action==='ai_provider_reserve')return providerAdmission(db,env,owner,d,now);
 if(['ai_decision_bind_task','ai_decision_bind','ai_decision_reserve','ai_decision_finish','ai_decision_get','ai_decision_list','ai_decision_cache','ai_decision_delete'].includes(action))return decisionAction(db,env,owner,d,now);
 if(action.startsWith('ai_workflow_runtime_')||action.startsWith('ai_workflow_memory_')||['ai_workflow_create','ai_workflow_get','ai_workflow_list'].includes(action)){
  const result=await workflowAction(db,env,owner,d,now);
  // Start the existing signed wake after durable consent commits. Identical
  // approval requests never wake twice; Cron remains recovery for lost delivery.
  if(action==='ai_workflow_runtime_background_grant'&&result.newly_recorded&&d.model_consent_json===undefined&&typeof ctx?.waitUntil==='function'){
   ctx.waitUntil(runImmediateStatisticsWake(env,now).catch(()=>{console.warn('Background immediate wake deferred to scheduled recovery');}));
  }
  return result;
 }
 if(['ai_vault_list','ai_vault_save','ai_vault_credentials'].includes(action))return vaultAction(db,env,owner,d,now);
 if(['ai_test_status','ai_test_reserve','ai_test_finish','ai_quota_status','ai_quota_get','ai_quota_reserve','ai_quota_finish','ai_task_list','ai_task_get','ai_task_reserve','ai_task_checkpoint','ai_task_finish','ai_task_decide','ai_task_overview'].includes(action))return aiQuota(db,owner,d,now,env);
 if(typeof action==='string'&&action.startsWith('agent_'))return agentDispatch(d,env,ctx,owner,now);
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
async function boundedBody(req,limit=600000){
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
 return body;
}
export default {
 async scheduled(_event,env){await runScheduledWake(env);},
 async fetch(req,env,ctx){
 try{if(new URL(req.url).pathname==='/health'&&req.method==='GET'){await env.DB.prepare('SELECT 1 FROM projects LIMIT 1').all();return json({ok:true,version:'1.0-rc-google',provider:'d1'})}if(new URL(req.url).pathname!=='/internal'||req.method!=='POST')return json({error:'Not found'},404);
 const mode=req.headers.get('X-Office-Auth')||'oidc';
 if(mode!=='oidc'&&mode!=='hmac-v1')return json({error:'Forbidden',verification:'auth_mode'},403);
 if(mode==='oidc'){const verification=await authorized(req,env);if(verification!=='ok')return json({error:'Forbidden',verification},403);}
 if(req.headers.get('Content-Type')?.split(';')[0].trim().toLowerCase()!=='application/json')return json({error:'JSON required'},415);
 const raw=await boundedBody(req);
 if(mode==='hmac-v1'){const verification=await verifyHmac(req,env,raw);if(verification!=='ok')return json({error:'Forbidden',verification},403);}
 let d;try{d=JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(raw))}catch{return json({error:'Invalid JSON'},400)}
 if(!d||typeof d!=='object'||Array.isArray(d)||typeof d.action!=='string'||d.action.length>64)return json({error:'Invalid JSON'},400);
 return json(await dispatch(d,env.DB,env,ctx));
 }catch(e){return json({error:e.status?e.message:'Cloud database error'},e.status||500)}
}};
