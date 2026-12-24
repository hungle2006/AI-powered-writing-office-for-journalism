import {skillAction,skillFence,skillsEnabled,skillAllows} from './workflow-skills.mjs';
import {revisionProtocol,revisionSources,applyRevision,validateEvidenceSelection,approvedEvidenceSelection} from './workflow-revisions.mjs';
// Durable extension of ai_workflows, not a second model runner or in-memory queue.
import {validProviderModel,taskModelAllowed} from './ai-provider-policy.mjs';
import {backgroundReceipt,listBackgroundCandidates,recordBackgroundGrant,requireBackgroundClaim,runnableDependencies} from './workflow-background.mjs';
import {backgroundModelFlag,modelReceiptPredicate} from './workflow-background-model.mjs';
const roles=['atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris'];
const permissions={native_search:['sofia'],search:['sofia'],evidence:['sofia','leo','noah','oliver','kai','mia','eva','hugo'],citation:['oliver','kai','hugo','iris'],statistics:['leo','noah','hugo'],knowledge:roles,review:['atlas','kai','eva','emma','luna','hugo','iris'],publication:['luna','iris']};
const active=['planning','retrieving','researching','reading','analyzing','computing','writing','reviewing'];
// Scoped to the existing one-shot offline pilot; never includes model leases.
const startedBackgroundStatistics=(alias='ai_workflow_runtime_nodes')=>`${alias}.kind='tool'
  AND ${alias}.tool='statistics' AND ${alias}.attempts=1 AND ${alias}.lease IS NOT NULL
  AND EXISTS(SELECT 1 FROM json_each(${alias}.events_json) e WHERE json_extract(e.value,'$.dispatch')='background')`;
// Pause/cancel prevents new effects but cannot stop an admitted model call.
const drainingBackgroundModel=(alias)=>`${alias}.kind='model'
  AND ${alias}.state IN('paused','cancelled') AND ${alias}.attempts=1 AND ${alias}.lease IS NOT NULL
  AND EXISTS(SELECT 1 FROM json_each(${alias}.events_json) e
     WHERE json_extract(e.value,'$.dispatch')='background')`;
const id=x=>typeof x==='string'&&/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(x);
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const fail=(status,message)=>{throw Object.assign(new Error(message),{status})};
const need=(ok,message,status=400)=>{if(!ok)fail(status,message)};
const canonical=x=>Array.isArray(x)?x.map(canonical):x&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])])):x;
const _enc=new TextEncoder(),json=x=>JSON.stringify(x),bounded=(x,n)=>_enc.encode(json(x)).length<=n;
const lineageProtocol='office.harness-recovery.v1';
const nodeIs=(n,name,role,kind,tool,deps)=>n?.id===name&&n.role===role&&n.kind===kind&&n.tool===tool&&json(n.deps)===json(deps);
const changes=r=>r.meta?.changes??r.changes??0;
const cleanSlot=(x,role,name)=>x&&Object.keys(x).length===3&&validProviderModel(x.provider,x.model)&&x.connection==='vault-'+role+'-'+name;
function validate(nodes,env,now){
 need(Array.isArray(nodes)&&nodes.length>=1&&nodes.length<=24&&bounded(nodes,18000),'Invalid task graph');
 const ids=new Set(),requests=new Set();
 for(const n of nodes){
  need(!n.repair||env.OFFICE_SCIENTIFIC_REVISIONS_ENABLED==='1','Scoped revision disabled',503);
  need(n&&/^[a-zA-Z0-9_-]{1,40}$/.test(n.id)&&!ids.has(n.id)&&id(n.request_id)&&!requests.has(n.request_id)&&roles.includes(n.role)&&['model','tool'].includes(n.kind),'Invalid task');ids.add(n.id);requests.add(n.request_id);
  need(Array.isArray(n.deps)&&n.deps.every(x=>typeof x==='string')&&new Set(n.deps).size===n.deps.length&&typeof n.instruction==='string'&&n.instruction.length<=2000&&Array.isArray(n.memory_ids)&&n.memory_ids.length<=8&&n.memory_ids.every(id)&&Number.isSafeInteger(n.priority)&&n.priority>=0&&n.priority<=9,'Invalid task contract');
  if(n.kind==='tool')need(permissions[n.tool]?.includes(n.role)&&n.parameters&&typeof n.parameters==='object'&&!Array.isArray(n.parameters)&&bounded(n.parameters,20000),'Tool permission denied',403);
  else need(n.tool===null&&Number.isSafeInteger(n.route?.revision)&&n.route.revision>0&&typeof n.route.auto==='boolean'&&cleanSlot(n.route.primary,n.role,'primary')&&(!n.route.auto||cleanSlot(n.route.fallback,n.role,'fallback'))&&taskModelAllowed(n.route.primary.provider,n.route.primary.model,env,now,{role:n.role,revision:n.route.revision,slot:'primary'})&&(!n.route.auto||taskModelAllowed(n.route.fallback.provider,n.route.fallback.model,env,now,{role:n.role,revision:n.route.revision,slot:'fallback'})),'Model route not authorized',409);
 }
 need(nodes.every(n=>n.deps.every(x=>ids.has(x)&&x!==n.id)),'Unknown dependency');
 const done=new Set();while(done.size<nodes.length){const ready=nodes.filter(n=>!done.has(n.id)&&n.deps.every(x=>done.has(x)));need(ready.length,'Cyclic graph');ready.forEach(n=>done.add(n.id))}
 return nodes;
}
function view(n){return {input_sha256:n.prepared_sha256,task_id:n.task_id,request_id:n.request_id,role:n.role,kind:n.kind,tool:n.tool,state:n.state,version:n.version,updated_at:n.updated_at,error_code:n.error_code,attempts:n.attempts,progress:n.state==='completed'?1:null,result:n.result_json?JSON.parse(n.result_json):null,events:JSON.parse(n.events_json),input:JSON.parse(n.input_json)}}
export async function runtimeAction(db,env,owner,d,now){
 need(env.OFFICE_HARNESS_ENABLED==='1','Unified Harness is disabled',503);need(id(owner),'Login required',401);
 const q=(sql,...p)=>db.prepare(sql).bind(...p);
 if(d.action.startsWith('ai_workflow_runtime_skill_'))return skillAction(db,env,owner,d,now);
 const project=async pid=>{need(id(pid),'Invalid project');const p=await q('SELECT revision FROM projects WHERE owner_id=? AND id=?',owner,pid).first();need(p,'Project unavailable',404);return p};
 const event=(state,task,tool=null,code=null)=>json({state,task_id:task,tool,timestamp:now,progress:state==='completed'?1:null,error_code:code});
 const appendEvent=(value)=>`json_insert(CASE WHEN json_array_length(events_json)>=40 THEN json_remove(events_json,'$[0]') ELSE events_json END,'$[#]',${value})`;
 const append=appendEvent('json(?)');
 if(d.action.startsWith('ai_workflow_memory_')){
  await project(d.project_id);
  // Private notes are scoped by the authenticated bridge session, not a proposed note scope.
  const viewer=id(d.viewer_session_id)?d.viewer_session_id:null;
  const visible="(scope NOT IN('working','session') OR session_id=?)";
  const live="owner_id=? AND project_id=? AND expires_at>?";
  if(d.action==='ai_workflow_memory_list'){
   const r=await q(`SELECT memory_id,scope,agent_id,session_id,title,content,provenance_json,version,updated_at,expires_at FROM ai_workflow_memory WHERE ${live} AND ${visible} ORDER BY updated_at DESC LIMIT 100`,owner,d.project_id,now,viewer).all();return {memories:r.results.map(r=>({...r,provenance:JSON.parse(r.provenance_json),provenance_json:undefined}))};
  }
  need(id(d.memory_id)&&Number.isSafeInteger(d.version)&&d.version>=0,'Invalid memory version');
  const current=`${live} AND ${visible} AND memory_id=? AND version=?`;
  const rowArgs=[owner,d.project_id,now,viewer,d.memory_id,d.version];
  if(d.action==='ai_workflow_memory_delete'){
   const r=await q(`DELETE FROM ai_workflow_memory WHERE ${current}`,...rowArgs).run();need(changes(r)===1,'Memory version changed',409);return {deleted:true};
  }
  need(d.action==='ai_workflow_memory_put'&&['working','session','project','agent','evidence','execution'].includes(d.scope)&&typeof d.title==='string'&&d.title.length<=120&&typeof d.content==='string'&&d.content.trim()&&d.content.length<=4000&&(!d.agent_id||roles.includes(d.agent_id))&&Number.isSafeInteger(d.ttl)&&d.ttl>=60&&d.ttl<=30*86400,'Invalid memory');
  const privateScope=d.scope==='working'||d.scope==='session';
  need(!privateScope||viewer,'Missing memory session',409);
  const targetSession=privateScope?viewer:null;
  if(d.version>0){
   const r=await q(`UPDATE ai_workflow_memory SET scope=?,agent_id=?,session_id=?,title=?,content=?,version=version+1,updated_at=?,expires_at=? WHERE ${current} RETURNING memory_id`,d.scope,d.agent_id||null,targetSession,d.title,d.content,now,now+d.ttl,...rowArgs).first();need(r,'Memory update conflict',409);
  }else{
   const r=await q(`INSERT INTO ai_workflow_memory SELECT ?,?,?,?,?,?,?,?,?,1,?,? WHERE (SELECT COUNT(*) FROM ai_workflow_memory WHERE ${live})<100 ON CONFLICT DO NOTHING RETURNING memory_id`,owner,d.project_id,d.memory_id,d.scope,d.agent_id||null,targetSession,d.title,d.content,json({authority:'user_supplied_untrusted',project_id:d.project_id}),now,now+d.ttl,owner,d.project_id,now).first();need(r,'Memory limit or conflict',409);
  }
  return {saved:true,memory_id:d.memory_id,version:d.version+1};
 }
 if(d.action==='ai_workflow_runtime_capabilities')return {excerpt_protocol:env.OFFICE_SCIENTIFIC_REVISIONS_ENABLED==='1'?'office.evidence-selection.v1':null,revision_protocol:env.OFFICE_SCIENTIFIC_REVISIONS_ENABLED==='1'?revisionProtocol:null,communication_protocol:env.OFFICE_HARNESS_COMMUNICATION_ENABLED==='1'?'office.agent-message.v1':null,assisted_protocol:env.OFFICE_HARNESS_ASSISTED_ENABLED==='1'?'office.harness-assisted.v1':null,recovery_protocol:env.OFFICE_HARNESS_RECOVERY_ENABLED==='1'&&env.OFFICE_HARNESS_ASSISTED_ENABLED==='1'?lineageProtocol:null};
 if(d.action==='ai_workflow_runtime_list'){
  const r=await q('SELECT w.workflow_id,w.goal,j.project_id,j.project_revision,j.control,j.priority,j.updated_at FROM ai_workflows w JOIN ai_workflow_runtime_jobs j USING(owner_id,workflow_id) WHERE w.owner_id=? ORDER BY j.priority DESC,j.updated_at DESC LIMIT 100',owner).all();return {workflows:r.results};
 }
 if(d.action==='ai_workflow_runtime_overview'){
  // The overview only needs these three JSON fragments, never complete input or result bodies.
  // SQLite -> returns JSON-encoded values, so JS preserves absent/null and truthiness semantics.
  const r=await q(`SELECT n.workflow_id,n.task_id,n.request_id,n.role,n.kind,n.tool,n.state,n.version,n.updated_at,n.error_code,w.goal,
    nullif(n.result_json,'') -> '$.model' AS result_model,n.input_json -> '$.route.primary.model' AS route_model,
    nullif(n.result_json,'') -> '$.diagnostic.usage' AS usage_json FROM ai_workflow_runtime_nodes n
    JOIN ai_workflows w USING(owner_id,workflow_id) WHERE n.owner_id=? ORDER BY n.updated_at DESC,n.task_id LIMIT 100`,owner).all();
  return {schema:'office.harness-overview.v1',as_of:now,tasks:r.results.map(n=>({workflow_id:n.workflow_id,task_id:n.task_id,request_id:n.request_id,agent_id:n.role,kind:n.kind,tool:n.tool,state:n.state,version:n.version,timestamp:n.updated_at,error_code:n.error_code,goal:n.goal,progress:n.state==='completed'?1:null,model:JSON.parse(n.result_model)||JSON.parse(n.route_model)||null,usage:JSON.parse(n.usage_json)||null}))};
 }
 if(d.action==='ai_workflow_runtime_background_candidates')return listBackgroundCandidates(db,env,owner,now);
 need(id(d.workflow_id),'Invalid workflow ID');
 if(d.action==='ai_workflow_runtime_create'){
  const p=await project(d.project_id);need(p.revision===d.project_revision&&hex(d.project_sha256),'Project revision changed',409);
  need(typeof d.goal==='string'&&d.goal.trim()&&d.goal.length<=1500&&Number.isSafeInteger(d.priority)&&d.priority>=0&&d.priority<=9,'Invalid goal or priority');
  const nodes=validate(d.nodes,env,now);
  need(nodes.every(n=>!n.repair),'Revision requires a saved source workflow',409);
  need(d.execution_mode===undefined||d.execution_mode==='assisted','Unknown execution mode');
  const boundedMode=d.execution_mode==='assisted';
  if(boundedMode){
   need(env.OFFICE_HARNESS_ASSISTED_ENABLED==='1','Assisted Harness disabled',503);
   need(nodes.length<=8&&nodes.filter(n=>n.kind==='model').length<=3,'Assisted step/model budget exceeded');
  }
  let recovery, parentProof, parentTaskProof;
  if(d.recovery_from!==undefined){
   need(boundedMode&&env.OFFICE_HARNESS_RECOVERY_ENABLED==='1','Assisted recovery disabled',503);
   const from=d.recovery_from;
   need(id(from)&&from!==d.workflow_id,'Invalid original workflow');
   const parent=await q(`SELECT j.version,j.project_sha256,w.goal,w.plan_json FROM ai_workflow_runtime_jobs j
     JOIN ai_workflows w USING(owner_id,workflow_id) WHERE j.owner_id=? AND j.workflow_id=?
     AND j.project_id=? AND j.project_revision=?`,owner,from,d.project_id,d.project_revision).first();
   need(parent&&parent.project_sha256===d.project_sha256&&parent.goal===d.goal,'Original revision unavailable',409);
   const parentPlan=JSON.parse(parent.plan_json),depth=(parentPlan.recovery?.depth??0)+1;
   need(parentPlan.schema==='office.harness.v1'&&parentPlan.execution_mode==='assisted'&&depth<=3,'Recovery chain limit',409);
   const validGraph=graph=>graph.length===3&&nodeIs(graph.find(n=>n.id==='native_search'),'native_search','sofia','tool','native_search',[])
     &&nodeIs(graph.find(n=>n.id==='assisted_draft'),'assisted_draft','mia','model',null,['native_search'])
     &&nodeIs(graph.find(n=>n.id==='review'),'review','eva','tool','review',['assisted_draft']);
   need(validGraph(parentPlan.nodes)&&validGraph(nodes),'Only the assisted Native Search research plan can be recovered',409);
   const lookup=nodes.find(n=>n.id==='native_search').parameters;
   const previous=parentPlan.nodes.find(n=>n.id==='native_search').parameters;
   need(typeof lookup.query==='string'&&lookup.query.trim()&&lookup.query===lookup.approved_public_value&&
     lookup.query.trim().toLowerCase()!==previous.query.trim().toLowerCase(),'Enter a different approved public query',409);
   const held=await q(`SELECT state,version,result_json FROM ai_workflow_runtime_nodes WHERE owner_id=? AND workflow_id=? AND task_id='native_search'`,owner,from).first();
   const packet=held?.result_json?JSON.parse(held.result_json).native_search?.packet:null;
   need(held?.state==='completed'&&packet?.schema==='office.web-evidence.v1'&&
     Array.isArray(packet.sources)&&packet.sources.length===0,'Original search must have a saved empty result',409);
   recovery={schema:lineageProtocol,parent_workflow_id:from,parent_search_version:held.version,depth};
   parentProof=parent;parentTaskProof=held;
  }
  const plan=json({schema:'office.harness.v1',nodes,...(boundedMode?{execution_mode:'assisted'}:{}),...(recovery?{recovery}:{})});need(bounded(JSON.parse(plan),18000),'Plan limit');
  const prior=await q('SELECT plan_json,goal FROM ai_workflows WHERE owner_id=? AND workflow_id=?',owner,d.workflow_id).first();
  if(prior){const meta=await q('SELECT project_id,project_revision,project_sha256 FROM ai_workflow_runtime_jobs WHERE owner_id=? AND workflow_id=?',owner,d.workflow_id).first();need(prior.plan_json===plan&&prior.goal===d.goal&&meta?.project_id===d.project_id&&meta.project_revision===d.project_revision&&meta.project_sha256===d.project_sha256,'Workflow ID reused for different input',409)}
  else{
   // Atomic transaction: create the existing workflow and all its runtime rows.
   const recoveryGuard=recovery?` AND EXISTS(SELECT 1 FROM ai_workflow_runtime_jobs old
       JOIN ai_workflows plan USING(owner_id,workflow_id) JOIN ai_workflow_runtime_nodes source USING(owner_id,workflow_id)
       WHERE old.owner_id=? AND old.workflow_id=? AND old.version=? AND plan.plan_json=?
       AND source.task_id='native_search' AND source.version=? AND source.result_json=?
       AND NOT EXISTS(SELECT 1 FROM ai_workflow_runtime_nodes n WHERE n.owner_id=old.owner_id AND n.workflow_id=old.workflow_id AND n.kind='model' AND n.attempts>0))
       AND NOT EXISTS(SELECT 1 FROM ai_workflows existing WHERE existing.owner_id=?
       AND json_extract(existing.plan_json,'$.recovery.parent_workflow_id')=?)`:'';
   const bindings=recovery?[owner,recovery.parent_workflow_id,parentProof.version,parentProof.plan_json,
      parentTaskProof.version,parentTaskProof.result_json,owner,recovery.parent_workflow_id]:[];
   const head=q('INSERT INTO ai_workflows(owner_id,workflow_id,goal,plan_json,created_at) SELECT ?,?,?,?,? WHERE (SELECT COUNT(*) FROM ai_workflows WHERE owner_id=?)<100'+recoveryGuard,owner,d.workflow_id,d.goal,plan,now,owner,...bindings);
   const meta=q('INSERT INTO ai_workflow_runtime_jobs(owner_id,workflow_id,project_id,project_revision,project_sha256,priority,updated_at,events_json) VALUES(?,?,?,?,?,?,?,?)',owner,d.workflow_id,d.project_id,d.project_revision,d.project_sha256,d.priority,now,json([JSON.parse(event('queued',null))]));
   try{await db.batch([head,meta,...nodes.map(n=>q('INSERT INTO ai_workflow_runtime_nodes(owner_id,workflow_id,task_id,request_id,role,kind,tool,deps_json,input_json,state,updated_at,events_json) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',owner,d.workflow_id,n.id,n.request_id,n.role,n.kind,n.tool,json(n.deps),json(n),n.deps.length?'waiting_dependency':'queued',now,json([JSON.parse(event(n.deps.length?'waiting_dependency':'queued',n.id,n.tool))])))]);}catch(error){const existing=await q('SELECT plan_json,goal FROM ai_workflows WHERE owner_id=? AND workflow_id=?',owner,d.workflow_id).first();const saved=await q('SELECT project_id,project_revision,project_sha256 FROM ai_workflow_runtime_jobs WHERE owner_id=? AND workflow_id=?',owner,d.workflow_id).first();need(existing?.plan_json===plan&&existing.goal===d.goal&&saved?.project_id===d.project_id&&saved.project_revision===d.project_revision&&saved.project_sha256===d.project_sha256,'Workflow creation conflict or limit',409)}
  }
 }
 const job=await q('SELECT j.*,w.goal,w.plan_json,w.created_at FROM ai_workflow_runtime_jobs j JOIN ai_workflows w USING(owner_id,workflow_id) WHERE j.owner_id=? AND j.workflow_id=?',owner,d.workflow_id).first();need(job,'Workflow unavailable',404);
 const savedPlan=JSON.parse(job.plan_json);
 if(d.action==='ai_workflow_runtime_events'){
  need(env.OFFICE_HARNESS_COMMUNICATION_ENABLED==='1','Agent communication disabled',503);
  const r=await q('SELECT * FROM office_runtime_events WHERE owner_id=? AND workflow_id=? AND expires_at>? ORDER BY sequence DESC LIMIT 200',owner,d.workflow_id,now).all();
  return {schema:'office.runtime-events.v1',events:r.results.map(e=>({...e,payload:JSON.parse(e.payload)})),coverage:{retention_days:7,max_owner_events:20000,max_display:200,historical_backfill:false,authority:'atomic SQLite triggers on existing runtime tables'}};
 }
 const assisted=savedPlan.execution_mode==='assisted';
 const expired=assisted&&now>=job.created_at+7200;
 if(d.action==='ai_workflow_runtime_append'){
  // Revisions add a tool step without editing or replaying existing work.
  // The job version, project revision, and the receipt fence every statement.
  need(env.OFFICE_HARNESS_ASSISTED_ENABLED==='1','Assisted Harness disabled',503);
  need(!expired&&job.control==='queued'&&d.version===job.version&&id(d.revision_id)&&
       typeof d.reason==='string'&&d.reason.trim()&&d.reason.length<=240,'Workflow changed or invalid revision',409);
  const prior=savedPlan,revisions=prior.revisions??[];
  const repairing=d.repair===true;
  need(prior.schema==='office.harness.v1'&&revisions.length<3&&prior.nodes.length<(repairing&&!assisted?24:8)
       &&(repairing&&!assisted||prior.nodes.filter(n=>n.kind==='model').length+(repairing?1:0)<=3)
       &&!revisions.some(r=>r.id===d.revision_id),'Assisted revision budget exhausted',409);
  const delegated=d.delegation!==undefined;
  if(delegated){
   need(env.OFFICE_HARNESS_COMMUNICATION_ENABLED==='1','Agent communication disabled',503);
   const handoff=d.delegation;
   need(handoff&&roles.includes(handoff.sender)&&roles.includes(handoff.receiver)&&handoff.sender!==handoff.receiver&&
     prior.nodes.some(n=>n.id===handoff.source_task_id&&n.role===handoff.sender)&&
     d.node?.role===handoff.receiver&&json(d.node.deps)===json([handoff.source_task_id]),'Delegation scope mismatch',403);
  }
  need(!(delegated&&repairing)&&(!d.node?.repair||repairing),'Invalid revision mode');
  const addition=delegated||repairing?validate([...prior.nodes,d.node],env,now).at(-1):validate([d.node],env,now)[0];
  if(repairing)await revisionSources(q,env,owner,d.workflow_id,addition);
  const sameAction=n=>n.kind===addition.kind&&n.role===addition.role&&n.tool===addition.tool&&json(canonical(n.parameters))===json(canonical(addition.parameters));
  need((repairing||addition.kind==='tool'&&(delegated||addition.deps.length===0))&&!prior.nodes.some(n=>n.id===addition.id||n.request_id===addition.request_id||!repairing&&sameAction(n)),'Only a new authorized task may be added',409);
  const receipt={id:d.revision_id,task_id:addition.id,reason:d.reason,version:revisions.length+1,timestamp:now,...(delegated?{delegation:d.delegation}:{})};
  const next=json({...prior,nodes:[...prior.nodes,addition],revisions:[...revisions,receipt]});
  need(bounded(JSON.parse(next),18000),'Plan limit');
  const bump=q(`UPDATE ai_workflow_runtime_jobs SET version=version+1,updated_at=?,events_json=${append}
    WHERE owner_id=? AND workflow_id=? AND version=? AND control='queued'
    AND EXISTS(SELECT 1 FROM projects p WHERE p.id=ai_workflow_runtime_jobs.project_id AND p.owner_id=ai_workflow_runtime_jobs.owner_id AND p.revision=ai_workflow_runtime_jobs.project_revision)
    AND NOT EXISTS(SELECT 1 FROM ai_workflow_runtime_nodes n WHERE n.owner_id=ai_workflow_runtime_jobs.owner_id AND n.workflow_id=ai_workflow_runtime_jobs.workflow_id AND n.state IN('planning','retrieving','researching','reading','analyzing','computing','writing','reviewing'))
    RETURNING version`,now,json({...receipt,state:'planning',revision_id:receipt.id}),owner,d.workflow_id,d.version);
  const proof="EXISTS(SELECT 1 FROM ai_workflow_runtime_jobs j WHERE j.owner_id=? AND j.workflow_id=? AND j.version=? AND json_extract(j.events_json,'$[#-1].revision_id')=?)";
  const guard=[owner,d.workflow_id,d.version+1,receipt.id];
  const update=q(`UPDATE ai_workflows SET plan_json=? WHERE owner_id=? AND workflow_id=? AND plan_json=? AND ${proof} RETURNING workflow_id`,next,owner,d.workflow_id,job.plan_json,...guard);
  const write=q(`INSERT INTO ai_workflow_runtime_nodes(owner_id,workflow_id,task_id,request_id,role,kind,tool,deps_json,input_json,state,updated_at,events_json)
    SELECT ?,?,?,?,?,?,?,?,?,?,?,? WHERE ${proof} AND EXISTS(SELECT 1 FROM ai_workflows WHERE owner_id=? AND workflow_id=? AND plan_json=?)
    ON CONFLICT(owner_id,workflow_id,task_id) DO NOTHING RETURNING task_id`,owner,d.workflow_id,addition.id,addition.request_id,addition.role,addition.kind,addition.tool,json(addition.deps),json(addition),delegated?'waiting_dependency':'queued',now,json([JSON.parse(event(delegated?'waiting_dependency':'queued',addition.id,addition.tool))]),...guard,owner,d.workflow_id,next);
  const out=await db.batch([bump,update,write]);
  need(out.every(x=>(x.results?.length??changes(x))===1),'Revision conflict; read workflow without replay',409);
  return {appended:true,receipt};
 }
 if(d.action==='ai_workflow_runtime_control'){
  need(['pause','resume','cancel'].includes(d.command)&&d.version===job.version,'Workflow changed or invalid control',409);need(job.control!=='cancelled','Cancelled workflow cannot be resumed',409);
  const control={pause:'paused',resume:'queued',cancel:'cancelled'}[d.command];
  const update=q(`UPDATE ai_workflow_runtime_jobs SET control=?,version=version+1,updated_at=?,events_json=${append} WHERE owner_id=? AND workflow_id=? AND version=? RETURNING version`,control,now,event(control,null),owner,d.workflow_id,d.version);
  // An already dispatched provider can finish its own ledger, but cannot turn a cancelled workflow into completed.
  const stop=q(`UPDATE ai_workflow_runtime_nodes SET state=?,version=version+1,updated_at=?,events_json=${append} WHERE owner_id=? AND workflow_id=? AND state!='completed' AND state!='cancelled' AND EXISTS(SELECT 1 FROM ai_workflow_runtime_jobs j WHERE j.owner_id=ai_workflow_runtime_nodes.owner_id AND j.workflow_id=ai_workflow_runtime_nodes.workflow_id AND j.control=? AND j.version=?)`,control,now,event(control,null),owner,d.workflow_id,control,d.version+1);
  let written;
  if(d.command==='resume'){
   // Resume a scoped Statistics claim, never its dispatch. Keep the original lease
   // and attempt, and never turn an uncertain effect into a fresh queued node.
   const pilot=startedBackgroundStatistics();
   const checkpoint=`(SELECT json_extract(e.value,'$.checkpoint_state') FROM json_each(events_json) e
     WHERE json_extract(e.value,'$.checkpoint_state') IN('completed','failed','retryable_error')
     ORDER BY e.key DESC LIMIT 1)`;
   // A settled checkpoint (manual or background) resumes as its recorded outcome:
   // a failure is never promoted to completed, nor stranded as paused.
   const recovered=`CASE WHEN result_json IS NOT NULL THEN COALESCE(${checkpoint},
        CASE WHEN error_code IS NULL AND json_extract(result_json,'$.provider_outcome')='completed'
        THEN 'completed' ELSE 'retryable_error' END)
     WHEN lease IS NOT NULL AND expires_at<=? THEN 'retryable_error'
     WHEN ${pilot} THEN 'computing'
     ELSE 'queued' END`;
   written=await db.batch([update,q(`UPDATE ai_workflow_runtime_nodes SET state=${recovered},version=version+1,updated_at=?,
      error_code=CASE WHEN lease IS NOT NULL AND result_json IS NULL AND expires_at<=? THEN 'outcome_unknown' ELSE error_code END
      WHERE owner_id=? AND workflow_id=? AND state='paused'
      AND (lease IS NULL OR result_json IS NOT NULL OR expires_at<=? OR (${pilot}))
      AND EXISTS(SELECT 1 FROM ai_workflow_runtime_jobs j
        WHERE j.owner_id=ai_workflow_runtime_nodes.owner_id AND j.workflow_id=ai_workflow_runtime_nodes.workflow_id
        AND j.control='queued' AND j.version=?)`,now,now,now,owner,d.workflow_id,now,d.version+1)]);
  }else written=await db.batch([update,stop]);
  need((written[0].results?.length||changes(written[0]))===1,'Workflow control conflict',409);
  return {controlled:true};
 }
 if(d.action==='ai_workflow_runtime_gate'){
  const n=await q('SELECT state,expires_at FROM ai_workflow_runtime_nodes WHERE owner_id=? AND workflow_id=? AND request_id=?',owner,d.workflow_id,d.request_id).first();return {allowed:job.control==='queued'&&n&&active.includes(n.state)&&n.expires_at>now};
 }
 if(['ai_workflow_runtime_get','ai_workflow_runtime_create'].includes(d.action)){
  // Lost model responses reconcile only from the existing authoritative ledger.
  const pending=await q(`SELECT n.task_id,n.kind,n.state,n.version,n.tool,n.lease,n.result_json,n.expires_at,l.status AS ledger_status,t.draft,t.provider,t.model
   FROM ai_workflow_runtime_nodes n LEFT JOIN ai_request_ledger l USING(owner_id,request_id) LEFT JOIN ai_task_records t USING(owner_id,request_id)
   WHERE n.owner_id=? AND n.workflow_id=? AND (n.state IN('planning','retrieving','researching','reading','analyzing','computing','writing','reviewing') OR (n.kind='model' AND n.state IN('paused','retryable_error')))`,owner,d.workflow_id).all();
  const reconcile=[];
  for(const n of pending.results){
   if(n.kind==='model'&&job.control==='queued'&&(active.includes(n.state)||['paused','retryable_error'].includes(n.state))&&n.ledger_status==='completed'&&n.draft){
    const spec=savedPlan.nodes.find(x=>x.id===n.task_id);let result={schema:'office.harness-result.v1',text:n.draft,provider:n.provider,model:n.model,recovered:true,verification:'draft_requires_human_review'},state='completed';
    if(spec?.repair){try{const source=await revisionSources(q,env,owner,d.workflow_id,spec);result={...result,...await applyRevision(source.text,spec.repair,n.draft),verification:'recovered_revision_requires_new_full_review'};}catch{state='failed';result={schema:'office.harness-result.v1',recovered:true,error:'invalid_or_stale_patch',verification:'held_requires_owner_review'};}}
    else{const original=await q('SELECT events_json FROM ai_workflow_runtime_nodes WHERE owner_id=? AND workflow_id=? AND task_id=?',owner,d.workflow_id,n.task_id).first();const selection=approvedEvidenceSelection(original);if(selection){await validateEvidenceSelection(q,owner,d.workflow_id,spec,selection);result.evidence_selection=selection;}}
    reconcile.push(q(`UPDATE ai_workflow_runtime_nodes SET state=?,version=version+1,result_json=?,error_code=NULL,updated_at=?,events_json=${append} WHERE owner_id=? AND workflow_id=? AND task_id=? AND version=? AND state=?`,state,json(result),now,event(state,n.task_id,n.tool),owner,d.workflow_id,n.task_id,n.version,n.state));
   }
   else if((active.includes(n.state)||(n.state==='paused'&&n.lease!==null&&n.result_json===null))&&n.expires_at<=now)reconcile.push(q(`UPDATE ai_workflow_runtime_nodes SET state='retryable_error',version=version+1,error_code='outcome_unknown',updated_at=?,events_json=${append} WHERE owner_id=? AND workflow_id=? AND task_id=? AND version=?`,now,event('retryable_error',n.task_id,n.tool,'outcome_unknown'),owner,d.workflow_id,n.task_id,n.version));
  }
  const read=q('SELECT * FROM ai_workflow_runtime_nodes WHERE owner_id=? AND workflow_id=? ORDER BY task_id',owner,d.workflow_id);
  // Keep the same per-node version predicates and recovery precedence. Batch only when writes are needed.
  const rows=reconcile.length?(await db.batch([...reconcile,read])).at(-1):await read.all();
  let approved=new Map();
  if(env.OFFICE_HARNESS_BACKGROUND_ENABLED==='1'&&job.control==='queued'&&rows.results.some(n=>n.state==='waiting_approval')){
   const {results}=await q(`SELECT n.task_id,g.expires_at FROM ai_workflow_background_grants g
     JOIN ai_workflow_runtime_nodes n ON n.owner_id=g.owner_id AND n.workflow_id=g.workflow_id AND n.task_id=g.task_id
     JOIN ai_workflow_runtime_jobs j ON j.owner_id=n.owner_id AND j.workflow_id=n.workflow_id
     JOIN projects p ON p.owner_id=j.owner_id AND p.id=j.project_id
     WHERE ${backgroundReceipt()} AND n.owner_id=? AND n.workflow_id=? AND n.state='waiting_approval'
       AND n.attempts=0 AND j.control='queued' AND p.revision=j.project_revision`,now,now,owner,d.workflow_id).all();
   approved=new Map(results.map(n=>[n.task_id,n.expires_at]));
  }
  const nodes=rows.results.map(n=>({...view(n),...(approved.has(n.task_id)?{background_expires_at:approved.get(n.task_id)}:{})}));
  return {workflow:{schema:'office.harness.v1',workflow_id:job.workflow_id,project_id:job.project_id,project_revision:job.project_revision,project_sha256:job.project_sha256,goal:job.goal,priority:job.priority,control:job.control,version:job.version,state:job.control!=='queued'?job.control:nodes.every(n=>n.state==='completed')?'completed':nodes.some(n=>active.includes(n.state))?'analyzing':nodes.some(n=>['failed','retryable_error'].includes(n.state))?'retryable_error':nodes.some(n=>n.state==='waiting_approval')?'waiting_approval':'queued',progress:{completed:nodes.filter(n=>n.state==='completed').length,total:nodes.length},nodes,execution_policy:assisted?{mode:'assisted',steps_max:8,model_dispatches_max:3,deadline:job.created_at+7200,expired}:null,revisions:savedPlan.revisions??[],...(savedPlan.recovery?{recovery:savedPlan.recovery}:{}),events:JSON.parse(job.events_json)}};
 }
 const node=await q('SELECT * FROM ai_workflow_runtime_nodes WHERE owner_id=? AND workflow_id=? AND task_id=?',owner,d.workflow_id,d.task_id).first();need(node,'Task unavailable',404);
 if(d.action==='ai_workflow_runtime_background_grant'){
  return recordBackgroundGrant(db,env,owner,job,node,d,now);
 }
 if(d.action==='ai_workflow_runtime_retry'){
  need(!assisted,'Assisted tasks are single-dispatch',409);
  need(job.control==='queued'&&node.kind==='tool'&&['statistics','knowledge','evidence','review','publication'].includes(node.tool)&&['failed','retryable_error'].includes(node.state)&&node.result_json!==null&&node.error_code!=='outcome_unknown'&&node.attempts<3&&node.version===d.version,'Only a settled offline tool can be retried',409);
  const r=await q(`UPDATE ai_workflow_runtime_nodes SET state='queued',lease=NULL,expires_at=NULL,prepared_sha256=NULL,result_json=NULL,error_code=NULL,version=version+1,updated_at=?,events_json=${append} WHERE owner_id=? AND workflow_id=? AND task_id=? AND version=? AND state IN('failed','retryable_error') AND result_json IS NOT NULL AND COALESCE(error_code,'')!='outcome_unknown' AND EXISTS(SELECT 1 FROM ai_workflow_runtime_jobs j WHERE j.owner_id=ai_workflow_runtime_nodes.owner_id AND j.workflow_id=ai_workflow_runtime_nodes.workflow_id AND j.control='queued')`,now,event('queued',node.task_id,node.tool,'manual_offline_retry'),owner,d.workflow_id,node.task_id,node.version).run();need(changes(r)===1,'Retry conflict',409);return {reset:true};
 }
 if(d.action==='ai_workflow_runtime_prepare'){
  if(d.evidence_selection!==undefined)await validateEvidenceSelection(q,owner,d.workflow_id,JSON.parse(node.input_json),d.evidence_selection);
  need(!assisted||env.OFFICE_HARNESS_ASSISTED_ENABLED==='1','Assisted Harness disabled',503);
  need(!expired,'Execution deadline reached',409);
  need(job.control==='queued'&&['queued','waiting_dependency','waiting_approval'].includes(node.state)&&node.version===d.version&&hex(d.input_sha256),'Task changed or held',409);
  const deps=JSON.parse(node.deps_json);const all=await q('SELECT task_id,state FROM ai_workflow_runtime_nodes WHERE owner_id=? AND workflow_id=?',owner,d.workflow_id).all();need(deps.every(x=>all.results.some(n=>n.task_id===x&&n.state==='completed')),'Dependencies unfinished',409);
  // A stale tab must not accidentally invalidate an approved background run.
  // Guard the same UPDATE that bumps the preview version; a read-then-check
  // could lose to a grant recorded by another tab in between.
  const protectBackground=env.OFFICE_HARNESS_BACKGROUND_ENABLED==='1'&&
    ((node.kind==='tool'&&node.tool==='statistics')||(node.kind==='model'&&env[backgroundModelFlag]==='1'));
  const noLiveGrant=protectBackground?` AND NOT EXISTS(
    SELECT 1 FROM ai_workflow_background_grants g
    JOIN ai_workflow_runtime_jobs j USING(owner_id,workflow_id)
    JOIN projects p ON p.owner_id=j.owner_id AND p.id=j.project_id
    WHERE ${backgroundReceipt('ai_workflow_runtime_nodes')} AND j.control='queued'
      AND p.revision=j.project_revision
  )`:'';
  const skill=d.skill_snapshot;
  if(skill!==undefined){
   need(skillsEnabled(env)&&skill&&Number.isSafeInteger(skill.epoch)&&skill.epoch>=0&&Number.isSafeInteger(skill.valid_until)&&skill.valid_until>now&&skill.valid_until<=now+600&&Array.isArray(skill.skills)&&skill.skills.length<=3,'Invalid skill snapshot');
   for(const ref of skill.skills){const row=await q(`SELECT agent_id,body,body_sha256 FROM office_skills WHERE owner_id=? AND project_id=? AND skill_id=? AND version=? AND status='active' AND expires_at>=?`,owner,job.project_id,ref.skill_id,ref.version,skill.valid_until).first();need(row&&row.body_sha256===ref.body_sha256&&['shared',node.role].includes(row.agent_id)&&JSON.parse(row.body).steps.every(step=>skillAllows(step,node.role,JSON.parse(node.input_json))),'Skill permission or version changed',409);}
  }
  const skillGuard=skill!==undefined?' AND COALESCE((SELECT epoch FROM office_skill_clock WHERE owner_id=?),0)=?':'';
  const prepared= q(`UPDATE ai_workflow_runtime_nodes
    SET state='waiting_approval',prepared_sha256=?,version=version+1,updated_at=?,events_json=${append}
    WHERE owner_id=? AND workflow_id=? AND task_id=? AND version=?
      AND state IN('queued','waiting_dependency','waiting_approval')${noLiveGrant}${skillGuard} RETURNING version`,
    d.input_sha256,now,d.evidence_selection?json({...JSON.parse(event('waiting_approval',node.task_id,node.tool)),evidence_selection:d.evidence_selection}):event('waiting_approval',node.task_id,node.tool),owner,d.workflow_id,node.task_id,node.version,
    ...(protectBackground?[now,now]:[]),...(skill!==undefined?[owner,skill.epoch]:[]));
  let receipt;
  if(skill!==undefined){const results=await db.batch([prepared,q(`INSERT INTO office_skill_receipts SELECT ?,?,?,?,?,?,? WHERE EXISTS(SELECT 1 FROM ai_workflow_runtime_nodes WHERE owner_id=? AND workflow_id=? AND task_id=? AND version=? AND prepared_sha256=?) ON CONFLICT(owner_id,workflow_id,task_id,input_sha256) DO UPDATE SET valid_until=excluded.valid_until,epoch=excluded.epoch,skills_json=excluded.skills_json`,owner,d.workflow_id,node.task_id,d.input_sha256,skill.epoch,skill.valid_until,json(skill.skills),owner,d.workflow_id,node.task_id,node.version+1,d.input_sha256)]);if(results[0].results?.length===1)receipt=results[0].results[0];}else receipt=await prepared.first();
  // RETURNING identifies the committed preview. D1 write metadata may report
  // zero changes even when this statement returned and persisted the new version.
  need(receipt?.version===node.version+1,protectBackground?'Bước đã thay đổi hoặc đang chờ chạy nền; hãy làm mới trạng thái':'Prepare conflict',409);
  return {prepared:true,version:receipt.version};
 }
 if(['ai_workflow_runtime_claim','ai_workflow_runtime_background_claim'].includes(d.action)){
  const background=d.action==='ai_workflow_runtime_background_claim';
  const spec=JSON.parse(node.input_json);
  if(spec.repair){need(!background,'Scoped revision requires foreground approval',409);await revisionSources(q,env,owner,d.workflow_id,spec);}
  if(background)requireBackgroundClaim(env,node,d.phase);
  need(!assisted||env.OFFICE_HARNESS_ASSISTED_ENABLED==='1','Assisted Harness disabled',503);
  need(!expired&&(!assisted||node.attempts===0),'Execution budget reached',409);
  need(job.control==='queued'&&hex(d.lease)&&hex(d.input_sha256)&&active.includes(d.phase)&&node.version===d.version,'Invalid or stale claim',409);
  const current=await project(job.project_id);need(current.revision===job.project_revision,'Project changed',409);
  const receiptGuard=background?` AND attempts=0 AND EXISTS(
    SELECT 1 FROM ai_workflow_background_grants g JOIN ai_workflow_runtime_jobs j USING(owner_id,workflow_id)
    WHERE ${backgroundReceipt('ai_workflow_runtime_nodes')}
      ${node.kind==='model'?`AND ${modelReceiptPredicate('ai_workflow_runtime_nodes')}`:''}
  )`:'';
  // Measure only post-approval background delay, from the exact receipt and the same
  // clock as the claim. The existing guard (not the metric) authorizes the effect.
  const claimHistory=background?appendEvent(`json_set(json(?),'$.approved_queue_wait_seconds',(
    SELECT ?-g.approved_at FROM ai_workflow_background_grants g
    WHERE g.owner_id=ai_workflow_runtime_nodes.owner_id AND g.workflow_id=ai_workflow_runtime_nodes.workflow_id
      AND g.task_id=ai_workflow_runtime_nodes.task_id AND g.node_version=ai_workflow_runtime_nodes.version
      AND g.input_sha256=ai_workflow_runtime_nodes.prepared_sha256
  ))`):append;
  const claimEvent=background?json({...JSON.parse(event(d.phase,node.task_id,node.tool)),dispatch:'background',claim_version:node.version+1}):event(d.phase,node.task_id,node.tool);
  const r=await q(`UPDATE ai_workflow_runtime_nodes SET state=?,lease=?,expires_at=?,attempts=attempts+1,version=version+1,updated_at=?,events_json=${claimHistory} WHERE owner_id=? AND workflow_id=? AND task_id=? AND version=? AND state='waiting_approval' AND prepared_sha256=? AND attempts<3 AND EXISTS(SELECT 1 FROM ai_workflow_runtime_jobs rev JOIN projects p ON p.id=rev.project_id AND p.owner_id=rev.owner_id WHERE rev.owner_id=ai_workflow_runtime_nodes.owner_id AND rev.workflow_id=ai_workflow_runtime_nodes.workflow_id AND p.revision=rev.project_revision) AND NOT EXISTS(SELECT 1 FROM ai_workflow_runtime_jobs j WHERE j.owner_id=? AND j.workflow_id=? AND j.control!='queued') AND ${runnableDependencies('ai_workflow_runtime_nodes')} AND (SELECT COUNT(*) FROM ai_workflow_runtime_nodes busy WHERE owner_id=? AND
   (busy.state IN('planning','retrieving','researching','reading','analyzing','computing','writing','reviewing') OR
   (busy.result_json IS NULL AND busy.expires_at>? AND
    ((busy.state='paused' AND ${startedBackgroundStatistics('busy')}) OR ${drainingBackgroundModel('busy')}))))<2${receiptGuard}${skillsEnabled(env)?skillFence():''} RETURNING task_id`,d.phase,d.lease,now+240,now,claimEvent,...(background?[now]:[]),owner,d.workflow_id,node.task_id,node.version,d.input_sha256,owner,d.workflow_id,owner,now,...(background?[now,now]:[]),...(skillsEnabled(env)?[now]:[])).first();return {granted:!!r};
 }
 if(d.action==='ai_workflow_runtime_finish'){
  need(hex(d.lease)&&['completed','failed','retryable_error'].includes(d.state)&&d.result&&typeof d.result==='object'&&!Array.isArray(d.result)&&bounded(d.result,64000),'Invalid checkpoint');
  const keys=['evidence_selection','revision','handoffs','skills','schema','text','provider','model','diagnostic','scientific','native_search','verification','llm_calls','ai_tokens','error','provider_outcome','context_sha256'];need(Object.keys(d.result).every(k=>keys.includes(k)),'Unknown checkpoint field');
  need(json(canonical(d.result.evidence_selection))===json(canonical(approvedEvidenceSelection(node))),'Evidence selection differs from approval',409);
  const spec=JSON.parse(node.input_json);
  if(spec.repair&&d.state==='completed'){
   const source=await revisionSources(q,env,owner,d.workflow_id,spec);
   const record=await q(`SELECT t.draft,l.status FROM ai_task_records t JOIN ai_request_ledger l USING(owner_id,request_id) WHERE t.owner_id=? AND t.request_id=?`,owner,node.request_id).first();
   need(record?.status==='completed','Revision provider outcome is not recorded',409);
   const validated=await applyRevision(source.text,spec.repair,record.draft);
   need(d.result.text===validated.text&&json(canonical(d.result.revision))===json(canonical(validated.revision)),'Revision output mismatch',409);
  }else need(!d.result.revision,'Unexpected revision proof',409);
  need(d.error_code===undefined||d.error_code===null||(typeof d.error_code==='string'&&/^[a-zA-Z0-9_.:-]{1,80}$/.test(d.error_code)),'Invalid error_code');
  const state="CASE (SELECT control FROM ai_workflow_runtime_jobs WHERE owner_id=ai_workflow_runtime_nodes.owner_id AND workflow_id=ai_workflow_runtime_nodes.workflow_id) WHEN 'cancelled' THEN 'cancelled' WHEN 'paused' THEN 'paused' ELSE ? END";
  const r=await q(`UPDATE ai_workflow_runtime_nodes SET state=${state},result_json=?,error_code=?,version=version+1,updated_at=?,events_json=json_insert(CASE WHEN json_array_length(events_json)>=40 THEN json_remove(events_json,'$[0]') ELSE events_json END,'$[#]',json_set(json(?),'$.checkpoint_state',?,'$.state',${state})) WHERE owner_id=? AND workflow_id=? AND task_id=? AND lease=? AND result_json IS NULL AND state IN('planning','retrieving','researching','reading','analyzing','computing','writing','reviewing','paused','cancelled') RETURNING state`,d.state,json(d.result),d.error_code||null,now,event(d.state,node.task_id,node.tool,d.error_code||null),d.state,d.state,owner,d.workflow_id,node.task_id,d.lease).first();need(r,'Stale or duplicate completion',409);return {recorded:true,state:r.state};
 }
 fail(400,'Unknown workflow runtime operation');
}
