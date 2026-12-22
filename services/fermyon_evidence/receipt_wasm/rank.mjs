// Only canonical metadata is accepted; no sources, prompts, or API calls.
export const SCHEMA='office.evidence.rank-receipts.v1';
const HEX=/^[a-f0-9]{64}$/;
const validInt=n=>Number.isSafeInteger(n)&&n>=0&&n<=1_000_000;
const keys=(obj,names)=>obj!==null&&typeof obj==='object'&&!Array.isArray(obj)&&Object.keys(obj).length===names.length&&names.every(k=>Object.prototype.hasOwnProperty.call(obj,k));
export async function rank(payload,digest){
 if(!keys(payload,['schema','candidates'])||payload.schema!==SCHEMA||!Array.isArray(payload.candidates)||payload.candidates.length<1||payload.candidates.length>500)throw Error('invalid_request');
 const seen=new Set(),rows=[];
 for(const x of payload.candidates){
  if(!keys(x,['source_id','source_sha256','start','end','evidence_id','source_index','relevance'])||typeof x.source_id!=='string'||!x.source_id||x.source_id.length>128||!HEX.test(x.source_sha256)||!validInt(x.start)||!validInt(x.end)||x.end<=x.start||!validInt(x.source_index)||typeof x.relevance!=='number'||!Number.isFinite(x.relevance)||x.relevance<0||x.relevance>1e6||typeof x.evidence_id!=='string'||seen.has(x.evidence_id))throw Error('invalid_candidate');
  const expected='ev-'+await digest(`${x.source_id}:${x.source_sha256}:${x.start}:${x.end}`);
  if(expected!==x.evidence_id)throw Error('receipt_mismatch');
  seen.add(x.evidence_id);rows.push(x);
 }
 rows.sort((a,b)=>b.relevance-a.relevance||a.source_index-b.source_index||a.start-b.start);
 return {schema:SCHEMA,verification:'identity_and_order_only',ranked:rows.slice(0,10).map(x=>({evidence_id:x.evidence_id,relevance:x.relevance})),llm_calls:0,ai_tokens:0};
}
