// Exact, single-attempt model consent. No model proposal can grant this scope.
import {taskModelAllowed} from './ai-provider-policy.mjs';
import {providerLimits} from './ai-provider-admission.mjs';

export const backgroundModelFlag='OFFICE_HARNESS_BACKGROUND_MODELS_ENABLED';
const encoder=new TextEncoder();
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const positive=x=>Number.isSafeInteger(x)&&x>0;
const fail=(status,message)=>{throw Object.assign(new Error(message),{status});};
const need=(ok,message,status=409)=>{if(!ok)fail(status,message);};
const canonical=value=>Array.isArray(value)?value.map(canonical):value&&typeof value==='object'
 ?Object.fromEntries(Object.keys(value).sort().map(key=>[key,canonical(value[key])])):value;
const stable=value=>JSON.stringify(canonical(value));
const keys=(value,names)=>value&&typeof value==='object'&&!Array.isArray(value)&&
 Object.keys(value).length===names.length&&names.every(name=>Object.hasOwn(value,name));
export async function sha256(value){
 return Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',encoder.encode(value))),b=>b.toString(16).padStart(2,'0')).join('');
}

export function requireBackgroundModel(env,node){
 need(env[backgroundModelFlag]==='1'&&env.OFFICE_AI_PROVIDER_QUOTA_ENABLED==='1','Background model scope or shared quota is disabled',503);
 const spec=JSON.parse(node.input_json);
 need(!JSON.parse(node.events_json).filter(e=>e.state==='waiting_approval').at(-1)?.evidence_selection,'Selected paragraph context requires foreground approval');
 need(!spec.repair&&node.kind==='model'&&node.tool===null&&spec.id!=='assisted_tool_advice'&&Array.isArray(spec.memory_ids)&&spec.memory_ids.length===0
   &&spec.route?.auto===false&&spec.route.fallback===null,'Model not eligible for exact background scope');
 return spec;
}

export async function validateModelConsent(env,owner,job,node,data,now){
 const spec=requireBackgroundModel(env,node),raw=data.model_consent_json;
 need(typeof raw==='string'&&encoder.encode(raw).length<=64000,'Invalid exact model consent',400);
 let material;try{material=JSON.parse(raw);}catch{fail(400,'Invalid exact model consent');}
 need(Array.isArray(material)&&material.length===2&&material[0]===owner&&
  await sha256(raw)===data.input_sha256,'Model consent digest mismatch');
 const preview=material[1],payload=preview?.payload,policy=preview?.background_model_policy;
 need(preview?.schema==='office.harness.v1'&&preview.workflow_id===node.workflow_id&&preview.task_id===node.task_id&&
  preview.request_id===node.request_id&&preview.agent_id===node.role&&preview.kind==='model'&&preview.tool===null&&
  preview.project_revision===job.project_revision,'Model consent does not match task');
 need(keys(payload,['role','mode','task','free','consent','save_history','vault_owner','vault_revision','primary','fallback','auto'])&&
  payload.role===node.role&&payload.mode==='task'&&payload.free===true&&payload.consent===true&&payload.save_history===true&&
  payload.vault_owner===owner&&payload.vault_revision===spec.route.revision&&payload.auto===false&&payload.fallback===null&&
  stable(payload.primary)===stable(spec.route.primary)&&typeof payload.task==='string'&&payload.task.trim()&&payload.task.length<=6000,
  'Model payload does not match approved primary route');
 need(policy&&positive(policy.max_output_tokens)&&positive(policy.system_prompt_utf8_bytes)&&
  positive(policy.reserved_tokens)&&policy.reserved_tokens>=encoder.encode(payload.task).length+policy.system_prompt_utf8_bytes+policy.max_output_tokens+256&&
  hex(policy.system_prompt_sha256)&&hex(policy.policy_sha256)&&policy.schema==='office.harness-background-model.v1'&&typeof policy.harness_assisted==='boolean',
  'Model token envelope or execution policy unavailable');
 need(taskModelAllowed(payload.primary.provider,payload.primary.model,env,now,{role:node.role,revision:payload.vault_revision,slot:'primary'}),
  'Model route no longer authorized');
 const limits=providerLimits(env,payload.primary.provider,payload.primary.model,now);
 need(policy.reserved_tokens<=limits.tpm&&policy.reserved_tokens<=limits.tpd,'Model token envelope exceeds background quota');
 const fingerprint=await sha256(pythonJSON(payload));
 need(preview.background_model_account_fingerprint===fingerprint,'Account payload fingerprint mismatch');
 return {raw,preview,payload,provider:payload.primary.provider,model:payload.primary.model,
  vault_revision:payload.vault_revision,reserved_tokens:policy.reserved_tokens,
  // AccountAI deliberately uses the legacy spaced canonical JSON fingerprint.
  // Compute that identical fingerprint on the server from the sealed payload.
  fingerprint};
}

function pythonJSON(value){
 if(Array.isArray(value))return '['+value.map(pythonJSON).join(', ')+']';
 if(value&&typeof value==='object')return '{'+Object.keys(value).sort().map(key=>JSON.stringify(key)+': '+pythonJSON(value[key])).join(', ')+'}';
 return JSON.stringify(value);
}

// Used inside atomic runtime admission and discovery. A stale vault revision
// blocks dispatch even if a caller races the service-side preflight.
export const modelReceiptPredicate=(node='n')=>`EXISTS(
 SELECT 1 FROM ai_workflow_background_model_payloads capsule
 JOIN ai_role_vault vault ON vault.owner_id=capsule.owner_id AND vault.role=${node}.role
 WHERE capsule.owner_id=${node}.owner_id AND capsule.workflow_id=${node}.workflow_id AND capsule.task_id=${node}.task_id
   AND capsule.node_version=${node}.version AND capsule.input_sha256=${node}.prepared_sha256
   AND capsule.vault_revision=vault.revision
)`;
