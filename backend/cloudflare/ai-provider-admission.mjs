// Optional provider admission shared by foreground and background AccountAI.
// Quotas come only from expiring server policy, never provider-name guesses.
import {vaultAction} from './ai-vault.mjs';
import {taskModelAllowed,testProviders,validProviderModel} from './ai-provider-policy.mjs';
const positive=x=>Number.isSafeInteger(x)&&x>0;
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const uuid=x=>typeof x==='string'&&/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(x);
const fail=(status,message)=>{throw Object.assign(new Error(message),{status});};
const need=(ok,message,status=409)=>{if(!ok)fail(status,message);};
const keys=(value,names)=>value&&typeof value==='object'&&!Array.isArray(value)&&
 Object.keys(value).length===names.length&&names.every(name=>Object.hasOwn(value,name));

export function providerLimits(env,provider,model,now){
 need(env.OFFICE_AI_PROVIDER_QUOTA_ENABLED==='1','Shared provider admission disabled',503);
 if(Object.hasOwn(env,'OFFICE_AI_PROVIDER_QUOTA_PILOT_SCOPE')){
  let pair;try{pair=JSON.parse(env.OFFICE_AI_PROVIDER_QUOTA_PILOT_SCOPE);}catch{}
  need(Array.isArray(pair)&&pair.length===2&&validProviderModel(...pair),'Provider pilot scope invalid',503);
  need(pair[0]===provider&&pair[1]===model,'Provider outside pilot scope',409);
 }
 let entries;try{entries=JSON.parse(env.OFFICE_AI_PROVIDER_LIMITS||'null');}catch{}
 need(Array.isArray(entries)&&entries.length>0&&entries.length<=100,'Provider quota policy unavailable',503);
 const matches=entries.filter(row=>row?.provider===provider&&row?.model===model);
 need(matches.length===1,'Provider quota scope unavailable',503);
 const row=matches[0];
 need(keys(row,['provider','model','rpm','tpm','rpd','tpd','approved_until','free_confirmed'])&&
  row.free_confirmed===true&&['rpm','tpm','rpd','tpd'].every(key=>positive(row[key])&&row[key]<=1000000000)&&
  positive(row.approved_until)&&now<row.approved_until&&row.approved_until<=now+31*86400,
  'Provider quota policy expired or invalid',503);
 return row;
}

export async function providerAdmission(db,env,owner,data,now){
 const limits=providerLimits(env,data.provider,data.model,now);
 need(['task','test'].includes(data.mode)&&uuid(data.request_id)&&hex(data.fingerprint)&&hex(data.lease)&&positive(data.vault_revision)&&
  positive(data.reserved_tokens)&&data.reserved_tokens<=1000000&&Number.isSafeInteger(data.system_prompt_utf8_bytes)&&data.system_prompt_utf8_bytes>=0&&
  data.system_prompt_utf8_bytes<=100000&&positive(data.max_output_tokens)&&data.max_output_tokens<=100000,
  'Invalid provider admission envelope',400);
 const q=(sql,...params)=>db.prepare(sql).bind(...params);
 const vault=await vaultAction(db,env,owner,{action:'ai_vault_credentials',role:data.role},now);
 const slot=[vault.primary,vault.fallback].find(slot=>slot?.connection===data.connection);
 need(vault.revision===data.vault_revision&&slot?.provider===data.provider&&slot?.model===data.model&&
  slot.approved_until>now&&(data.mode==='test'?testProviders(env).includes(data.provider)&&validProviderModel(data.provider,data.model):
   taskModelAllowed(data.provider,data.model,env,now,{role:data.role,
   revision:data.vault_revision,slot:data.connection==='vault-'+data.role+'-primary'?'primary':'fallback'})),
  'Provider vault route changed or unauthorized');
 let ledger=await q(`SELECT l.status,t.prompt,t.role FROM ai_request_ledger l
  LEFT JOIN ai_task_records t USING(owner_id,request_id)
  WHERE l.owner_id=? AND l.request_id=? AND l.fingerprint=? AND l.lease=?`,owner,data.request_id,data.fingerprint,data.lease).first();
 if(!ledger&&env.OFFICE_AI_TEST_QUOTA_ENABLED==='1'&&data.mode==='test')ledger=await q(`SELECT status FROM ai_connection_tests
  WHERE owner_id=? AND request_id=? AND fingerprint=? AND lease=?`,owner,data.request_id,data.fingerprint,data.lease).first();
 need(ledger?.status==='reserved'&&(!ledger.role||(ledger.role===data.role&&data.mode==='task')),'Provider request ledger unavailable');
 const prompt=ledger.prompt||'Reply only: OK.';
 need((data.mode!=='task'||data.system_prompt_utf8_bytes>0)&&
  data.reserved_tokens>=new TextEncoder().encode(prompt).length+data.system_prompt_utf8_bytes+data.max_output_tokens+256,
  'Provider token envelope is below its approved payload');
 const row=await q(`INSERT INTO ai_provider_admissions(owner_id,request_id,provider,model,reserved_tokens,created_at)
  SELECT ?,?,?,?,?,? WHERE NOT EXISTS(
   SELECT 1 FROM ai_workflow_runtime_nodes n JOIN ai_workflow_runtime_jobs j USING(owner_id,workflow_id)
   WHERE n.owner_id=? AND n.request_id=? AND (j.control!='queued' OR n.expires_at<=?)
  ) AND
   (SELECT COUNT(*) FROM ai_provider_admissions WHERE owner_id=? AND provider=? AND model=? AND created_at>?)<?
   AND (SELECT COALESCE(SUM(reserved_tokens),0) FROM ai_provider_admissions WHERE owner_id=? AND provider=? AND model=? AND created_at>?)<=?
   AND (SELECT COUNT(*) FROM ai_provider_admissions WHERE owner_id=? AND provider=? AND model=? AND created_at>?)<?
   AND (SELECT COALESCE(SUM(reserved_tokens),0) FROM ai_provider_admissions WHERE owner_id=? AND provider=? AND model=? AND created_at>?)<=?
  ON CONFLICT(owner_id,request_id,provider,model) DO NOTHING RETURNING request_id`,
  owner,data.request_id,data.provider,data.model,data.reserved_tokens,now,
  owner,data.request_id,now,
  owner,data.provider,data.model,now-60,limits.rpm,
  owner,data.provider,data.model,now-60,limits.tpm-data.reserved_tokens,
  owner,data.provider,data.model,now-86400,limits.rpd,
  owner,data.provider,data.model,now-86400,limits.tpd-data.reserved_tokens).first();
 return {granted:!!row,status:row?'reserved':'provider_quota_or_duplicate'};
}
