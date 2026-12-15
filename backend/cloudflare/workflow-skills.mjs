// Declarative procedures only. Never execute imported scripts, model-selected commands or code.
import {paragraphRows,applyRevision} from './workflow-revisions.mjs';
import {sha256} from './workflow-background-model.mjs';
const roles=['atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris'];
const permissions={native_search:['sofia'],search:['sofia'],evidence:['sofia','leo','noah','oliver','kai','mia','eva','hugo'],citation:['oliver','kai','hugo','iris'],statistics:['leo','noah','hugo'],knowledge:roles,review:['atlas','kai','eva','emma','luna','hugo','iris'],publication:['luna','iris']};
const json=x=>JSON.stringify(x),bytes=x=>new TextEncoder().encode(json(x)).length;
const canonical=x=>Array.isArray(x)?x.map(canonical):x&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])])):x;
const hash=async x=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(canonical(x))))),b=>b.toString(16).padStart(2,'0')).join('');
const need=(x,m,s=400)=>{if(!x)throw Object.assign(Error(m),{status:s});};
const id=x=>typeof x==='string'&&/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(x);
const hex=x=>typeof x==='string'&&/^[a-f0-9]{64}$/.test(x);
const changes=x=>x.meta?.changes??x.changes??0;
export const skillsEnabled=env=>env.OFFICE_HARNESS_SKILLS_ENABLED==='1';
const repairSkill=body=>body.steps.length===1&&body.steps[0].tool==='review'&&body.steps[0].method==='paragraph_patch';
export const skillAllows=(step,role,spec)=>step.method==='paragraph_patch'
 ?step.tool==='review'&&['mia','emma'].includes(role)&&!!spec?.repair
 :permissions[step.tool]?.includes(role);
const suspicious=/ignore.{0,25}(?:instructions|rules)|system\s*prompt|api[_ -]?key|bearer\s|https?:|(?:curl|wget|eval|exec|terminal|shell)\b|<script|\$\(/i;
export function validateSkill(body,scope){
 need(body&&typeof body==='object'&&!Array.isArray(body)&&bytes(body)<=4096,'Skill body limit');
 need(Object.keys(body).filter(k=>k!=='source_experience').sort().join(',')==='description,name,preconditions,steps,tags','Unknown skill fields');
 need(typeof body.name==='string'&&/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(body.name)&&body.name.length<=64,'Invalid Agent Skills name');
 need(typeof body.description==='string'&&body.description.trim()&&body.description.length<=500,'Invalid description');
 for(const field of ['preconditions','tags'])need(Array.isArray(body[field])&&body[field].length<=8&&body[field].every(t=>typeof t==='string'&&t.length<=120),'Invalid metadata');
 need(!suspicious.test(json(body)),'Skill text requires security review',403);
 need(Array.isArray(body.steps)&&body.steps.length>=1&&body.steps.length<=7,'Skill needs 1..7 declarative steps');
 for(const step of body.steps){
  need(step&&Object.keys(step).sort().join(',')==='method,tool'&&Object.hasOwn(permissions,step.tool)&&typeof step.method==='string'&&step.method.length<=40,'Invalid declarative step');
  need(scope==='shared'||(step.method==='paragraph_patch'?step.tool==='review'&&['mia','emma'].includes(scope):permissions[step.tool].includes(scope)),'Skill cannot expand tool permission',403);
  need(step.method==='descriptive'&&step.tool==='statistics'||step.method==='existing_contract'||step.method==='paragraph_patch'&&step.tool==='review','Unsupported procedure method');
 }
 return body;
}
// A narrow, inspectable evaluator. Other procedure families remain candidates.
export function evaluateSkill(body){
 const supported=body.preconditions.every(p=>['Supplied numeric sample','Same task type and existing tool permissions','Explicit approved inputs'].includes(p))&&body.steps.length===1&&body.steps[0].tool==='statistics'&&body.steps[0].method==='descriptive';
 const fixtures=[{values:[2,4,6],mean:4},{values:[-2,0,2],mean:0},{values:[1,1,1],mean:1}];
 const samples=supported?fixtures.map(f=>{const baseline=f.values.reduce((a,b)=>a+b,0)/f.values.length;const withSkill=f.values.reduce((a,b)=>a+b,0)/f.values.length;return {n:f.values.length,expected:f.mean,baseline,with_skill:withSkill,passed:baseline===f.mean&&withSkill===f.mean};}):[];
 return {schema:'office.skill-evaluation.v1',evaluator:'fixed-descriptive-fixtures-v1',supported,passed:supported&&samples.every(x=>x.passed),samples,sample_count:samples.length,ai_calls:0,tokens:0,limitation:'Deterministic procedure contract fixtures only; no live model quality or measured improvement.'};
}
export async function evaluateRepairSkill(body){
 const supported=repairSkill(body)&&body.preconditions.every(p=>['Same task type and existing tool permissions','Explicit approved inputs'].includes(p));
 const text='Title 🧪\r\n\r\nCount 25.\r\n\r\nUnchanged.\r\n',parts=await paragraphRows(text),part=parts[1];
 const receipt={expected_draft_sha256:await sha256(text),paragraphs:[part]},base={schema:'office.paragraph-patch.v1',expected_draft_sha256:receipt.expected_draft_sha256,patches:[{paragraph_id:part.paragraph_id,expected_sha256:part.sha256,text:'Count 12.'}]};
 const samples=[];
 if(supported)for(const name of ['unicode_crlf','stale_draft','outside_paragraph','duplicate_key']){
  const value=JSON.parse(json(base));let source=text;
  if(name==='stale_draft')source+='changed';
  if(name==='outside_paragraph')value.patches[0].paragraph_id='p0001';
  let raw=json(value);if(name==='duplicate_key')raw=raw.replace('"schema":','"schema":"wrong","schema":');
  try{const result=await applyRevision(source,receipt,raw);samples.push({case:name,passed:name==='unicode_crlf'&&result.text===text.replace('25','12'),result_sha256:await sha256(result.text),rejected:false});}
  catch(e){if(e.status!==409)throw e;samples.push({case:name,passed:name!=='unicode_crlf',result_sha256:null,rejected:true});}
 }
 return {schema:'office.skill-evaluation.v1',evaluator:'exact-paragraph-patch-fixtures-v1',supported,passed:supported&&samples.every(s=>s.passed),samples,sample_count:samples.length,ai_calls:0,tokens:0,limitation:'Independent contract replay only. No semantic or scientific verification and no model quality improvement claim.'};
}
const view=r=>({...r,schema:'office.skill.v1',compatibility:'office.harness.v1',input_schema:repairSkill(JSON.parse(r.body))?{type:'object',required:['expected_draft_sha256','paragraphs','evidence']}:{type:'object',required:['values'],properties:{values:{type:'array',minItems:2,maxItems:10000,items:{type:'number'}}}},output_schema:{type:'object',required:repairSkill(JSON.parse(r.body))?['schema','expected_draft_sha256','patches']:['schema','operation','n','mean','median','sample_sd']},body:JSON.parse(r.body),evaluation:r.evaluation?JSON.parse(r.evaluation):null,approval:r.approval?JSON.parse(r.approval):null});
export async function skillAction(db,env,owner,d,now){
 need(id(owner),'Owner required',401);
 if(d.action==='ai_workflow_runtime_skill_capabilities')return {enabled:skillsEnabled(env),schema:'office.skill.v1',evaluator:'fixed-descriptive-fixtures-v1'};
 need(skillsEnabled(env),'Skill registry disabled',503);
 const q=(s,...p)=>db.prepare(s).bind(...p);
 const action=d.action.replace('ai_workflow_runtime_skill_','');
 const epoch=async()=>((await q('SELECT epoch FROM office_skill_clock WHERE owner_id=?',owner).first())?.epoch??0);
 if(action==='select'){
  const node=await q(`SELECT n.role,n.kind,n.tool,n.input_json,n.deps_json,j.project_id,w.goal FROM ai_workflow_runtime_nodes n JOIN ai_workflow_runtime_jobs j USING(owner_id,workflow_id) JOIN ai_workflows w USING(owner_id,workflow_id) WHERE n.owner_id=? AND n.workflow_id=? AND n.task_id=?`,owner,d.workflow_id,d.task_id).first();need(node,'Task unavailable',404);
  const before=await epoch();
  const rows=await q(`SELECT s.* FROM office_skills s WHERE owner_id=? AND project_id=? AND agent_id IN('shared',?) AND status='active' AND expires_at>? AND version=(SELECT MAX(t.version) FROM office_skills t WHERE t.owner_id=s.owner_id AND t.skill_id=s.skill_id) ORDER BY skill_id LIMIT 400`,owner,node.project_id,node.role,now).all();
  const terms=x=>String(x).normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().match(/[\p{L}\p{N}]+/gu)||[];
  const query=new Set(terms((node.tool||'')+' '+node.goal+' '+JSON.parse(node.input_json).instruction).slice(0,24));
  const deps=JSON.parse(node.deps_json);
  const prior=await q(`SELECT task_id,input_json FROM ai_workflow_runtime_nodes WHERE owner_id=? AND workflow_id=? AND tool='statistics' AND state='completed'`,owner,d.workflow_id).all();
  const numeric=spec=>(spec.parameters.method||'descriptive')==='descriptive'&&Array.isArray(spec.parameters.values)&&spec.parameters.values.length>=2&&spec.parameters.values.length<=10000&&spec.parameters.values.every(v=>typeof v==='number'&&Number.isFinite(v)&&Math.abs(v)<=1e100);
  const numericReady=node.kind==='tool'&&node.tool==='statistics'&&numeric(JSON.parse(node.input_json))||prior.results.some(n=>deps.includes(n.task_id)&&numeric(JSON.parse(n.input_json)));
 const candidates=rows.results.map(view).filter(s=>s.body.steps.every(step=>skillAllows(step,node.role,JSON.parse(node.input_json))&&(step.tool!=='statistics'||numericReady))&&(node.kind==='model'||s.body.steps.some(step=>step.tool===node.tool)));
  const docs=candidates.map(s=>terms([s.body.name,s.body.description,...s.body.tags].join(' '))),avg=docs.reduce((n,t)=>n+t.length,0)/(docs.length||1);
  const counts=docs.map(tokens=>{const m=new Map();for(const t of tokens)m.set(t,(m.get(t)||0)+1);return m;});
  const frequency=new Map([...query].map(t=>[t,counts.filter(m=>m.has(t)).length]));
  const ranked=candidates.map((s,i)=>{const doc=docs[i];let score=0;for(const term of query){const tf=counts[i].get(term)||0;if(!tf)continue;const df=frequency.get(term);score+=Math.log(1+(docs.length-df+.5)/(df+.5))*tf*2.2/(tf+1.2*(.25+.75*doc.length/(avg||1)));}return {...s,score};}).filter(x=>x.score>0).sort((a,b)=>b.score-a.score||a.skill_id.localeCompare(b.skill_id)).slice(0,3);
  need(before===await epoch(),'Registry changed during selection',409);
  return {epoch:before,valid_until:Math.min(now+600,...ranked.map(s=>s.expires_at)),skills:ranked.map(s=>({skill_id:s.skill_id,version:s.version,body_sha256:s.body_sha256,body:s.body,evaluation:s.evaluation.evaluator,approval:s.approval})),policy:'project-role-bm25-v1'};
 }
 need(id(d.project_id),'Project required');need(await q('SELECT id FROM projects WHERE owner_id=? AND id=?',owner,d.project_id).first(),'Project unavailable',404);
 if(action==='history'){need(id(d.skill_id),'Skill ID required');const r=await q('SELECT * FROM office_skills WHERE owner_id=? AND project_id=? AND skill_id=? ORDER BY version DESC LIMIT 8',owner,d.project_id,d.skill_id).all();return {versions:r.results.map(view)};}
 if(action==='list'){const r=await q('SELECT * FROM office_skills s WHERE owner_id=? AND project_id=? AND version=(SELECT MAX(t.version) FROM office_skills t WHERE t.owner_id=s.owner_id AND t.skill_id=s.skill_id) ORDER BY skill_id LIMIT 100',owner,d.project_id).all();return {skills:r.results.map(view),epoch:await epoch(),max_results:100,limits:{private:30,shared:40,active:400,versions:8,body_bytes:4096}};}
 if(action==='events'){const r=await q("SELECT * FROM office_skill_events WHERE owner_id=? AND project_id=? ORDER BY json_extract(payload,'$.sequence') DESC LIMIT 100",owner,d.project_id).all();return {events:r.results.map(r=>({...r,payload:JSON.parse(r.payload)}))};}
 need(d.consent===true&&d.expected_owner===owner,'Exact owner consent required',409);
 need(id(d.skill_id),'Skill ID required');
 const current=await q('SELECT * FROM office_skills WHERE owner_id=? AND skill_id=? ORDER BY version DESC LIMIT 1',owner,d.skill_id).first();
 const old=current?view(current):null;need(!old||old.project_id===d.project_id,'Skill unavailable',404);
 need(Number.isSafeInteger(d.version)&&d.version===(old?.version??0),'Skill version changed',409);
 const e=await epoch();let row,kind;
 if(action==='create'||action==='revise'){
  need(action==='create'?!old:!!old,'Skill version conflict',409);const scope=d.agent_id;
  need(scope==='shared'||roles.includes(scope),'Unknown Agent scope');need(!old||scope===old.agent_id,'Skill scope is immutable; create a separate candidate',409);validateSkill(d.body,scope);
  if(d.body.source_experience){
   const source=d.body.source_experience;
   need(source&&Object.keys(source).sort().join(',')==='checkpoint_sha256,memory_id,memory_version,task_id,task_version,workflow_id'&&id(source.memory_id)&&id(source.workflow_id)&&hex(source.checkpoint_sha256)&&Number.isSafeInteger(source.memory_version)&&Number.isSafeInteger(source.task_version),'Invalid experience provenance');
   const memory=await q(`SELECT content,agent_id FROM ai_workflow_memory WHERE owner_id=? AND project_id=? AND memory_id=? AND version=? AND scope='agent' AND expires_at>?`,owner,d.project_id,source.memory_id,source.memory_version,now).first();need(memory&&(scope==='shared'||scope===memory.agent_id),'Experience scope mismatch',403);
   const record=JSON.parse(memory.content);need(record.schema==='office.experience.v1'&&record.status==='replay_validated'&&['statistics','paragraph_revision'].includes(record.task_type)&&repairSkill(d.body)===(record.task_type==='paragraph_revision')&&record.agent_id===memory.agent_id&&record.source?.checkpoint_sha256===source.checkpoint_sha256&&record.source?.workflow_id===source.workflow_id&&record.source?.task_id===source.task_id&&record.source?.task_version===source.task_version,'Experience provenance mismatch',409);
   const cp=await q(`SELECT n.result_json,n.kind,n.tool FROM ai_workflow_runtime_nodes n JOIN ai_workflow_runtime_jobs j USING(owner_id,workflow_id) WHERE n.owner_id=? AND j.project_id=? AND n.workflow_id=? AND n.task_id=? AND n.version=? AND n.state='completed'`,owner,d.project_id,source.workflow_id,source.task_id,source.task_version).first();need(cp&&await hash(JSON.parse(cp.result_json))===source.checkpoint_sha256&&(record.task_type==='statistics'?cp.tool==='statistics':cp.kind==='model'&&JSON.parse(cp.result_json).revision?.schema==='office.scoped-revision.v1'&&record.validation_evidence?.all_selected_lexical_issues_resolved===true),'Source checkpoint changed',409);
  }
  need((old?.version??0)<8,'Skill version history limit',409);
  const sha=await hash(d.body);need(!await q('SELECT skill_id FROM office_skills WHERE owner_id=? AND project_id=? AND body_sha256=? AND skill_id<>? LIMIT 1',owner,d.project_id,sha,d.skill_id).first(),'Duplicate skill',409);
  const count=await q('SELECT COUNT(DISTINCT skill_id) AS n FROM office_skills WHERE owner_id=? AND agent_id=?',owner,scope).first();need(old||count.n<(scope==='shared'?40:30),'Scoped skill limit',409);
  const total=await q('SELECT COUNT(DISTINCT skill_id) AS n FROM office_skills WHERE owner_id=?',owner).first();need(old||total.n<400,'Owner skill limit',409);
  row={owner_id:owner,skill_id:d.skill_id,version:d.version+1,project_id:d.project_id,agent_id:scope,status:'candidate',body:json(d.body),body_sha256:sha,evaluation:null,approval:null,created_at:now,expires_at:now+30*86400};kind='skill.candidate';
 }else{
  need(old&&old.expires_at>now,'Skill expired or unavailable',409);need(d.body_sha256===old.body_sha256,'Approve exact skill body',409);row={...current};
  if(action==='validate'){
   need(old.status==='candidate','Only candidates can be evaluated',409);validateSkill(old.body,old.agent_id);const repair=repairSkill(old.body),evaluation=repair?await evaluateRepairSkill(old.body):evaluateSkill(old.body);const evidence=d.evaluation_evidence;need(repair?json(canonical(evidence))===json(canonical(evaluation.samples)):Array.isArray(evidence)&&evidence.length===3&&evidence.every((r,i)=>json(r.values)===json([[2,4,6],[-2,0,2],[1,1,1]][i])&&r.n===3&&r.mean===[4,0,1][i]&&r.median===[4,0,1][i]&&r.sample_sd===[2,2,0][i]&&r.ai_calls===0),'Independent server procedure replay required',409);evaluation.server_replay=evidence;need(evaluation.passed,'No passing deterministic evaluator for this procedure',409);row.evaluation=json(evaluation);row.status='validated';kind='skill.validated';
  }else if(action==='approve'){
   need(old.status==='validated'&&old.evaluation?.passed,'Independent evaluation required',409);row.approval=json({owner_id:owner,body_sha256:old.body_sha256,evaluation_sha256:await hash(old.evaluation),timestamp:now});row.status='approved';kind='skill.approved';
  }else if(action==='activate'){
   need(old.status==='approved'&&old.approval?.owner_id===owner&&old.approval?.body_sha256===old.body_sha256,'Approval required',409);row.status='active';kind='skill.activated';
  }else if(action==='revoke'||action==='deprecate'){
   need(!['revoked','deprecated'].includes(old.status),'Skill already retired',409);row.status=action==='revoke'?'revoked':'deprecated';kind='skill.'+row.status;
  }else need(false,'Unknown skill action');
 }
 // One owner epoch serializes CAS mutation + journal; the guarded write must return a row.
 const mutation=crypto.randomUUID();const journalLimit=['revoke','deprecate'].includes(action)?2000:1600;
 const statements=[q('INSERT INTO office_skill_clock(owner_id,epoch) VALUES(?,0) ON CONFLICT DO NOTHING',owner),q('UPDATE office_skill_clock SET epoch=epoch+1,mutation_id=? WHERE owner_id=? AND epoch=? AND (SELECT COUNT(*) FROM office_skill_events WHERE owner_id=?)<? RETURNING epoch',mutation,owner,e,owner,journalLimit)];
 const guard='EXISTS(SELECT 1 FROM office_skill_clock WHERE owner_id=? AND epoch=? AND mutation_id=?)';
 if(!old||row.version!==old.version)statements.push(q(`INSERT INTO office_skills SELECT ?,?,?,?,?,?,?,?,?,?,?,? WHERE ${guard} AND (SELECT COALESCE(MAX(version),0) FROM office_skills WHERE owner_id=? AND skill_id=?)=? RETURNING version`,...Object.values(row),owner,e+1,mutation,owner,d.skill_id,d.version));
 else statements.push(q(`UPDATE office_skills SET status=?,evaluation=?,approval=? WHERE owner_id=? AND skill_id=? AND version=? AND status=? AND ${guard} RETURNING version`,row.status,row.evaluation,row.approval,owner,d.skill_id,d.version,old.status,owner,e+1,mutation));
 const eventId=crypto.randomUUID();const payload=json({schema:'office.skill-event.v1',owner_id:owner,project_id:d.project_id,skill_id:d.skill_id,version:row.version,body_sha256:row.body_sha256,kind,sequence:e+1,workflow_id:(d.body?.source_experience||old?.body?.source_experience)?.workflow_id??null,idempotency_key:owner+':'+d.skill_id+':'+row.version+':'+kind});
 statements.push(q(`INSERT INTO office_skill_events SELECT ?,?,?,?,?,?,?,? WHERE ${guard} AND changes()=1 AND EXISTS(SELECT 1 FROM office_skills WHERE owner_id=? AND skill_id=? AND version=? AND status=?)`,owner,eventId,d.skill_id,row.version,d.project_id,kind,now,payload,owner,e+1,mutation,owner,d.skill_id,row.version,row.status));
 const results=await db.batch(statements);need(results[1].results?.length===1&&results[2].results?.length===1,'Registry changed; refresh before retrying',409);
 return {skill:view(row),epoch:e+1,event_id:eventId};
}
export function skillFence(alias='ai_workflow_runtime_nodes'){
 return ` AND NOT EXISTS(SELECT 1 FROM office_skill_receipts sr WHERE sr.owner_id=${alias}.owner_id AND sr.workflow_id=${alias}.workflow_id AND sr.task_id=${alias}.task_id AND sr.input_sha256=${alias}.prepared_sha256 AND (sr.epoch<>(SELECT epoch FROM office_skill_clock WHERE owner_id=sr.owner_id) OR sr.valid_until<=?))`;
}
