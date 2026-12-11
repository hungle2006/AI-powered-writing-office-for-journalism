// A syntactic ID audit, not a fact check or an approval.
const nativeId=/^web-[a-f0-9]{24}-[0-9]{1,12}$/;
const snapshotId=/^(?:web-)?([a-f0-9]{64})$/;
export function checkDraftCitations(text,node,workflow,project){
 const refs=[...new Set([...text.matchAll(/\[((?:web-[^\]\s]{1,68}|[a-f0-9]{64}|S[0-9]{1,9}))\]/g)].map(m=>m[1]))];
 const native=new Map(), conflicts=new Set(), deps=new Set(node.input?.deps||[]);
 for(const step of workflow?.nodes||[]){
  if(!deps.has(step.task_id)||step.state!=='completed'||step.tool!=='native_search')continue;
  const snapshot=step.result?.native_search, packet=snapshot?.packet;
  if(snapshot?.schema!=='office.harness-native.v1'||packet?.schema!=='office.web-evidence.v1'||!Array.isArray(packet.sources))continue;
  for(const row of packet.sources){
   if(!nativeId.test(row?.evidence_id)||typeof row.excerpt!=='string'||row.verification!=='retrieved_not_fact_verified')continue;
   const prev=native.get(row.evidence_id);
   if(prev&&(prev.id!==row.id||prev.body_sha256!==row.body_sha256||prev.excerpt!==row.excerpt||prev.url!==row.url))conflicts.add(row.evidence_id);
   native.set(row.evidence_id,row);
  }
 }
 const matchingRevision=project?.id===workflow?.project_id&&project?.revision===workflow?.project_revision&&Array.isArray(project?.sources);
 return refs.map(id=>{
  if(native.has(id)&&!conflicts.has(id))return {id,kind:'native',source:native.get(id)};
  const full=snapshotId.exec(id)?.[1];
  if(full){
   const matches=[...native.values()].filter(row=>row.id===full&&!conflicts.has(row.evidence_id));
   if(matches.length===1)return {id,kind:'source-only',source:matches[0]};
  }
  if(/^S[1-9][0-9]{0,8}$/.test(id)&&matchingRevision&&+id.slice(1)<=project.sources.length)return {id,kind:'project'};
  return {id,kind:'unresolved'};
 });
}
export function renderDraftCitations(container,refs){
 function add(parent,tag,content){
  const element=container.ownerDocument.createElement(tag);element.textContent=content;parent.append(element);return element;
 }
 container.replaceChildren();
 add(container,'p','Bản nháp chờ người duyệt. Đối chiếu mã nguồn không xác minh nội dung và không phê duyệt xuất bản.');
 if(!refs.length){add(container,'p','Chưa thấy mã nguồn dạng [S1] hoặc [web-…]. Kiểm tra các nhận định cần dẫn nguồn.');return}
 const list=add(container,'ul','');
 for(const {id,kind,source} of refs){
  const item=add(list,'li','['+id+'] '+({native:'Khớp trích đoạn đã truy xuất; chưa xác minh nhận định.','source-only':'Mã trang, chưa phải mã trích đoạn. Đối chiếu nhận định trước khi sửa.',project:'Mã nguồn thuộc phiên bản dự án; mở Cloud để đối chiếu nhận định.',unresolved:'Chưa đối chiếu được với nguồn đã lưu; cần kiểm tra.'})[kind]);
  if(!source)continue;
  if(kind==='source-only')add(item,'p','Mã trích đoạn để đối chiếu: ['+source.evidence_id+']');
  add(item,'p',source.title||'Nguồn đã lập chỉ mục');
  add(item,'blockquote',source.excerpt);
  let url;try{url=new URL(source.url)}catch{}
  if(url?.protocol==='https:'&&!url.username&&!url.password){
   const link=add(item,'a','Mở trang gốc');link.href=url.href;link.target='_blank';link.rel='noopener noreferrer';
  }
 }
}
