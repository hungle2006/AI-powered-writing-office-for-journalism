// Exact paragraph validation for the existing runtime. No queue or provider.
import {sha256} from './workflow-background-model.mjs';
export const revisionProtocol='office.scoped-revision.v1';
const fail=message=>{throw Object.assign(new Error(message),{status:409});};
const need=(ok,message)=>{if(!ok)fail(message);};
const canonical=x=>Array.isArray(x)?x.map(canonical):x&&typeof x==='object'?Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])])):x;
export const revisionDigest=x=>sha256(JSON.stringify(canonical(x)));
// Same publication character policy as manuscript_chars.py. Unicode mode
// rejects lone surrogates, not valid astral symbols such as emoji.
const UNSUPPORTED_MANUSCRIPT = /[\x00-\x08\x0b\x0c\x0e-\x1f\uD800-\uDFFF\uFFFE\uFFFF]/u;
const keys=(x,names)=>x&&typeof x==='object'&&!Array.isArray(x)&&Object.keys(x).length===names.length&&names.every(k=>Object.hasOwn(x,k));
export async function paragraphRows(text){
 need(typeof text==='string'&&text.trim()&&new TextEncoder().encode(text).length<=64000,'Draft unavailable');
 const rows=[];let start=0;
 for(const m of [...text.matchAll(/\r?\n[ \t]*\r?\n/g),{index:text.length,0:''}]){
  const content=text.slice(start,m.index);
  if(content.trim())rows.push({paragraph_id:'p'+String(rows.length+1).padStart(4,'0'),start,end:m.index,text:content,sha256:await sha256(content)});
  start=m.index+m[0].length;
 }
 need(rows.length<=200,'Paragraph limit');return rows;
}
export const approvedEvidenceSelection=node=>JSON.parse(node.events_json).filter(e=>e.state==='waiting_approval').at(-1)?.evidence_selection;
export async function validateEvidenceSelection(q,owner,wid,spec,selection){
 need(spec.kind==='model'&&!spec.repair&&Array.isArray(selection)&&selection.length>=1&&selection.length<=4,'Invalid model excerpt authority');
 const seen=new Set(),rows=[];
 for(const s of selection){
  need(keys(s,['source_task_id','parent_evidence_id','start','end','source_excerpt_sha256'])&&spec.deps.includes(s.source_task_id)
   &&Number.isSafeInteger(s.start)&&Number.isSafeInteger(s.end)&&s.start>=0&&s.end>s.start,'Invalid source paragraph scope');
  const n=await q('SELECT * FROM ai_workflow_runtime_nodes WHERE owner_id=? AND workflow_id=? AND task_id=?',owner,wid,s.source_task_id).first();
  need(n?.state==='completed'&&n.tool==='evidence','Excerpt dependency unavailable');
  const result=JSON.parse(n.result_json),item=result.scientific?.matches?.find(x=>x.evidence_id===s.parent_evidence_id||!x.evidence_id&&x.source_id===s.parent_evidence_id);
  need(item&&await sha256(item.text)===s.source_excerpt_sha256,'Excerpt source changed');
  const parts=await paragraphRows(item.text),part=parts.find(p=>Array.from(item.text.slice(0,p.start)).length===s.start&&Array.from(item.text.slice(0,p.end)).length===s.end);
  need(part,'Not an entire exact source paragraph');
  const selection_id='ev-'+await revisionDigest([await revisionDigest(result),s.parent_evidence_id,s.start,s.end]);
  need(!seen.has(selection_id),'Duplicate excerpt paragraph');seen.add(selection_id);rows.push({selection_id,excerpt:part.text});
 }
 return rows;
}
export async function revisionSources(q,env,owner,wid,spec){
 need(env.OFFICE_SCIENTIFIC_REVISIONS_ENABLED==='1','Scoped revision disabled');
 const r=spec.repair;
 need(r?.schema===revisionProtocol&&['mia','emma'].includes(spec.role)&&r.assigned_agent===spec.role&&spec.kind==='model'
  &&r.scope==='replace_selected_paragraphs_only'&&r.execution_permission==='exact_foreground_approval_required'
  &&r.human_review_required===true&&spec.memory_ids.length===0,'Invalid revision authority');
 need(Array.isArray(r.paragraphs)&&r.paragraphs.length>=1&&r.paragraphs.length<=4
  &&Array.isArray(r.issue_ids)&&r.issue_ids.length>=1&&r.issue_ids.length<=12&&new Set(r.issue_ids).size===r.issue_ids.length
  &&r.issue_ids.every(x=>/^issue-[a-f0-9]{64}$/.test(x))&&Array.isArray(r.evidence)&&r.evidence.length>=1&&r.evidence.length<=8
  &&new Set(r.evidence.map(e=>e.evidence_id)).size===r.evidence.length,'Invalid revision selection');
 const read=async id=>q('SELECT * FROM ai_workflow_runtime_nodes WHERE owner_id=? AND workflow_id=? AND task_id=?',owner,wid,id).first();
 const draft=await read(r.draft_id),review=await read(r.review_id);
 need(draft?.kind==='model'&&draft.state==='completed'&&draft.version===r.draft_version
  &&review?.state==='completed'&&review.version===r.review_version
  &&(review.tool==='review'&&JSON.parse(review.deps_json).includes(draft.task_id)
    ||review.task_id===draft.task_id&&JSON.parse(review.result_json).revision?.schema===revisionProtocol),'Stale revision source');
 const text=JSON.parse(draft.result_json).text;
 need(await sha256(text)===r.expected_draft_sha256&&await revisionDigest(JSON.parse(review.result_json))===r.review_sha256
  &&JSON.parse(review.result_json).scientific?.citation_audit?.claim_audit?.draft_sha256===r.expected_draft_sha256,'Review hash mismatch');
 const paragraphs=await paragraphRows(text),seen=new Set();
 for(const selected of r.paragraphs){const p=paragraphs.find(p=>p.paragraph_id===selected.paragraph_id);
  // Python offsets count code points; use our own UTF-16 offsets for JS slicing.
  need(p&&!seen.has(p.paragraph_id)&&p.text===selected.text&&p.sha256===selected.sha256,'Paragraph scope changed');seen.add(p.paragraph_id);
 }
 const sourceIds=[...new Set([draft.task_id,review.task_id,...r.evidence.map(e=>e.source_task_id)])];
 need(JSON.stringify([...spec.deps].sort())===JSON.stringify(sourceIds.sort()),'Unexpected revision dependency');
 for(const e of r.evidence){
  const n=await read(e.source_task_id);
  need(n?.kind==='tool'&&n.state==='completed'&&n.version===e.source_version&&JSON.parse(draft.deps_json).includes(n.task_id),'Evidence outside draft dependencies');
  const result=JSON.parse(n.result_json),items=n.tool==='native_search'?result.native_search?.packet?.sources:result.scientific?.matches;
  const item=items?.find(x=>(x.evidence_id??x.source_id)===(e.parent_evidence_id??e.evidence_id));
  let excerpt=item?.excerpt??item?.text;
  if(e.selection){const selected=await validateEvidenceSelection(q,owner,wid,{kind:'model',deps:JSON.parse(draft.deps_json)},[e.selection]);need(selected[0].selection_id===e.evidence_id,'Selected evidence ID changed');excerpt=selected[0].excerpt;}
  need(item&&excerpt===e.excerpt&&await sha256(e.excerpt)===e.excerpt_sha256
    &&await revisionDigest(result)===e.checkpoint_sha256,'Evidence provenance mismatch');
 }
 return {draft,review,text,paragraphs};
}
// JSON.parse accepts duplicate keys. The patch protocol deliberately rejects them.
export function strictPatchJSON(text){
 need(typeof text==='string'&&text.length<=64000,'Invalid patch JSON');let i=0;
 const ws=()=>{while(/\s/.test(text[i]??'')&&i<text.length)i++;};
 function value(depth=0){
  need(depth<12,'Patch JSON depth');ws();const c=text[i];
  if(c==='"'){const start=i++;while(i<text.length){if(text[i]==='\\'){i+=2;continue;}if(text[i++]==='"')return JSON.parse(text.slice(start,i));}fail('Invalid string');}
  if(c==='{'||c==='['){i++;ws();const object=c==='{',out=object?{}:[];if(text[i]===(object?'}':']')){i++;return out;}
   while(i<text.length){if(object){const key=value(depth+1);need(typeof key==='string'&&!Object.hasOwn(out,key),'Duplicate patch key');ws();need(text[i++]===':','Invalid JSON');Object.defineProperty(out,key,{value:value(depth+1),enumerable:true});}
    else out.push(value(depth+1));ws();const end=text[i++];if(end===(object?'}':']'))return out;need(end===',','Invalid JSON');}fail('Unclosed JSON');}
  const m=/^(?:null|true|false|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?)/.exec(text.slice(i));need(m,'Invalid JSON value');i+=m[0].length;return JSON.parse(m[0]);
 }
 const out=value();ws();need(i===text.length,'Trailing patch JSON');return out;
}
export async function applyRevision(text,receipt,raw){
 const patch=strictPatchJSON(raw);
 need(keys(patch,['schema','expected_draft_sha256','patches'])&&patch.schema==='office.paragraph-patch.v1'
  &&patch.expected_draft_sha256===receipt.expected_draft_sha256&&await sha256(text)===receipt.expected_draft_sha256,'Patch draft mismatch');
 need(Array.isArray(patch.patches)&&patch.patches.length>=1&&patch.patches.length<=receipt.paragraphs.length,'Invalid patch count');
 const all=await paragraphRows(text),allowed=new Set(receipt.paragraphs.map(p=>p.paragraph_id)),seen=new Set(),replacements=[];
 for(const change of patch.patches){const p=all.find(p=>p.paragraph_id===change.paragraph_id);
  need(keys(change,['paragraph_id','expected_sha256','text'])&&p&&allowed.has(p.paragraph_id)&&!seen.has(p.paragraph_id)
   &&p.sha256===change.expected_sha256&&typeof change.text==='string'&&change.text.trim()
   &&!/\r?\n[ \t]*\r?\n/.test(change.text)&&!UNSUPPORTED_MANUSCRIPT.test(change.text),'Patch outside approved paragraph');
  seen.add(p.paragraph_id);replacements.push({...p,replacement:change.text});
 }
 let cursor=0,output='';for(const p of replacements.sort((a,b)=>a.start-b.start)){output+=text.slice(cursor,p.start)+p.replacement;cursor=p.end;}output+=text.slice(cursor);
 need(new TextEncoder().encode(output).length<=64000,'Patched draft exceeds budget');
 const proofs=await Promise.all(patch.patches.map(async p=>({paragraph_id:p.paragraph_id,expected_sha256:p.expected_sha256,result_sha256:await sha256(p.text)})));
 return {text:output,revision:{schema:revisionProtocol,expected_draft_sha256:receipt.expected_draft_sha256,
  result_draft_sha256:await sha256(output),scope_sha256:await revisionDigest(receipt),patches:proofs,
  unselected_content_preserved:true,recheck:'entire revised draft; methods, abstract and conclusions need human review',status:'applied_to_new_checkpoint_requires_review'}};
}
