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
   if(prev&&(prev.id!==row.id||prev.body_sha256!==row.body_sha256||prev.excerpt!==row.excerpt||prev.url!==row.url||prev.title!==row.title))conflicts.add(row.evidence_id);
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
function add(parent,tag,content){
 const element=parent.ownerDocument.createElement(tag);
 element.textContent=content;parent.append(element);return element;
}
export function renderDraftCitations(container,refs){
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

// This panel reads saved output only; opening it never fetches source content.
export function renderSavedExcerpts(container,tool,result){
 container.replaceChildren();
 const native=result?.native_search, index=tool==='native_search';
 const scientific=result?.scientific;
 const sources=index&&native?.schema==='office.harness-native.v1'&&native.packet?.schema==='office.web-evidence.v1'
  ?native.packet.sources:
  tool==='knowledge'&&scientific?.operation==='knowledge'?scientific.matches:null;
 if(!Array.isArray(sources))return false;
 const rows=sources.flatMap(row=>{
  if(!row||typeof row.evidence_id!=='string'||typeof row.title!=='string')return [];
  if(index){
   if(!nativeId.test(row.evidence_id)||typeof row.excerpt!=='string'||!row.excerpt.trim()||
      row.verification!=='retrieved_not_fact_verified')return [];
   let url;try{url=new URL(row.url)}catch{}
   const publicLink=url?.protocol==='https:'&&!url.username&&!url.password?url:null;
   return [{id:row.evidence_id,title:row.title,text:row.excerpt,link:publicLink}];
  }
  if(!/^S[1-9][0-9]*$/.test(row.source_id)||typeof row.text!=='string'||!row.text.trim())return [];
  return [{id:row.source_id,title:row.title,text:row.text,link:null}];
 });
 add(container,'p',index
  ?'Trích đoạn từ chỉ mục công khai đã lưu, không phải kết quả tìm toàn Internet.'
  :'Đoạn trích từ nguồn đã lưu trong dự án, được chọn theo từ khóa.');
 if(!rows.length){
  add(container,'p',sources.length?'Chưa thể đọc đoạn trích từ dữ liệu đã lưu.':'Không tìm thấy đoạn trích phù hợp.');
  return true;
 }
 const limit=4;
 const pager=add(container,'div','');pager.className='harness-review-pager';
 pager.hidden=rows.length<=limit;
 const prev=add(pager,'button','Trang trước'), count=add(pager,'span',''), next=add(pager,'button','Trang sau');
 prev.type=next.type='button';count.setAttribute('role','status');
 const list=add(container,'div','');list.className='harness-saved-excerpt-list';
 let page=0;
 function paint(){
  const from=page*limit,to=Math.min(from+limit,rows.length);
  list.replaceChildren();
  for(const {id,title,text,link} of rows.slice(from,to)){
   const detail=add(list,'details','');detail.className='harness-review-group';
   const label=add(detail,'summary','');
   add(label,'span',title||'Nguồn đã lưu');
   if(link)add(label,'small',link.hostname);
   const meta=add(detail,'p','Mã nguồn: ['+id+']');meta.className='harness-excerpt-id';
   add(detail,'blockquote',text);
   if(link){
    const anchor=add(detail,'a','Mở trang gốc');anchor.href=link.href;
    anchor.target='_blank';anchor.rel='noopener noreferrer';
   }
  }
  count.textContent=(from+1===to?to:(from+1)+'–'+to)+' / '+rows.length;
  prev.disabled=page===0;next.disabled=to===rows.length;
 }
 function move(delta,button,other){page+=delta;paint();if(button.disabled)other.focus()}
 prev.addEventListener('click',()=>move(-1,prev,next));next.addEventListener('click',()=>move(1,next,prev));
 paint();
 if(rows.length<sources.length)add(container,'p','Một số đoạn trích không có đủ dữ liệu để hiển thị.');
 return true;
}

const citationReasons=new Map([
 ['unknown_source_id','Mã trích dẫn không có trong nguồn đã lưu'],
 ['conflicting_source_identity','Cùng mã trích dẫn có nhiều đoạn nguồn khác nhau'],
 ['source_missing_excerpt','Nguồn không có đoạn trích'],
 ['numeric_line_without_source_id','Dòng có số liệu nhưng thiếu mã trích dẫn'],
 ['numeric_clause_without_source_id','Mệnh đề có số liệu nhưng thiếu mã trích dẫn'],
]);
const traceStates=new Map([
 ['literal_match','Trùng cách ghi số; chưa xác minh nhận định'],
 ['numeric_context_requires_review','Cần đối chiếu ngữ cảnh của số liệu'],
 ['not_found_in_cited_excerpts','Không thấy số này trong đoạn được dẫn'],
 ['no_cited_excerpt','Không có đoạn trích để đối chiếu số này'],
]);
const contextReasons=new Map([
 ['different_explicit_unit','khác đơn vị'],
 ['missing_explicit_percent_unit','thiếu đơn vị phần trăm hoặc điểm phần trăm ở một bên'],
 ['different_nearby_explicit_year','khác năm được nêu'],
 ['different_explicit_as_of_date','khác ngày chốt số liệu'],
 ['different_statistical_quantity','khác đại lượng thống kê'],
 ['different_statistical_comparator','khác dấu so sánh thống kê'],
 ['different_explicit_population','khác đối tượng được ghi rõ'],
 ['different_explicit_sample_size','khác cỡ mẫu được ghi rõ'],
 ['different_explicit_denominator','khác mẫu số được ghi rõ'],
]);
const labels=(codes,dictionary)=>(Array.isArray(codes)?codes:[]).map(code=>dictionary.get(code)||'Cần rà soát thêm').join('; ');
const lineIsValid=line=>Number.isSafeInteger(line)&&line>0;
const claimStates=new Map([
 ['supported','Khớp nguyên văn với đoạn đã lưu; cần duyệt độ tin cậy nguồn'],
 ['partially_supported','Bằng chứng hỗ trợ một phần'],
 ['unsupported','Chưa có bằng chứng gắn với nhận định'],
 ['contradicted','Có bằng chứng mâu thuẫn cần đối chiếu'],
 ['unverifiable','Chưa thể đối chiếu nguồn'],
 ['needs_human_review','Cần người duyệt nội dung và ngữ cảnh'],
]);

const claimReasons=new Map([
 ...citationReasons,
 ['no_assigned_evidence','Chưa gắn bằng chứng'],
 ['verbatim_clause_in_cited_excerpt','Có câu khớp nguyên văn'],
 ['other_cited_excerpts_not_matched_verbatim','Một số nguồn dẫn không có câu khớp nguyên văn'],
 ['semantic_support_not_established','Chưa xác định nguồn có hỗ trợ nội dung'],
 ['explicit_numeric_context_mismatch','Số liệu cần đối chiếu ngữ cảnh'],
 ['same_wording_different_integer','Có đoạn nguồn cùng cách diễn đạt nhưng ghi số khác'],
 ['causal_inference_requires_review','Cần kiểm tra suy luận nhân quả'],
]);
const CLAIMS_PER_PAGE=6;

function reviewGroup(container,title){
 const detail=add(container,'details','');
 detail.className='harness-review-group';
 add(detail,'summary',title);
 return detail;
}

function renderClaims(container,audit){
 if(audit?.schema!=='office.claim-attribution.v1'||!Array.isArray(audit.claims))return;
 const claims=audit.claims.filter(claim=>lineIsValid(claim?.line)&&typeof claim.claim_text==='string');
 const detail=reviewGroup(container,'Đối chiếu từng nhận định ('+claims.length+')');
 add(detail,'p','Khớp nguyên văn chỉ chứng minh nguồn có đoạn đó. Độ chính xác khoa học và suy luận vẫn cần người duyệt.');
 if(!claims.length)add(detail,'p','Chưa có nhận định nào để hiển thị.');
 const pager=add(detail,'div','');
 pager.className='harness-review-pager';
 pager.hidden=claims.length<=CLAIMS_PER_PAGE;
 const prev=add(pager,'button','Trang trước'), counter=add(pager,'span',''), next=add(pager,'button','Trang sau');
 prev.type=next.type='button';
 counter.setAttribute('role','status');
 const list=add(detail,'ol','');
 list.className='harness-review-claims';
 let page=0;
 function renderPage(){
  const from=page*CLAIMS_PER_PAGE, to=Math.min(from+CLAIMS_PER_PAGE,claims.length);
  list.replaceChildren();list.start=from+1;
  for(const claim of claims.slice(from,to)){
   const item=add(list,'li','');
   const label=add(item,'header','');
   add(label,'span','Dòng '+claim.line);
   add(label,'strong',(claimStates.get(claim.verification_status)||'Cần người duyệt')+'.');
   const statement=add(item,'p',claim.claim_text);
   statement.className='harness-review-statement';
   const why=labels(claim.reasons,claimReasons);
   if(why)add(item,'p',why+'.');
   const excerpts=(Array.isArray(claim.exact_excerpts)?claim.exact_excerpts:[])
    .filter(excerpt=>typeof excerpt?.source_id==='string'&&typeof excerpt.text==='string');
   if(excerpts.length){
    const sources=add(item,'details','');
    sources.className='harness-review-sources';
    add(sources,'summary','Đoạn trích đã lưu ('+excerpts.length+')');
    for(const excerpt of excerpts){
     const quote=add(sources,'figure','');
     add(quote,'figcaption','['+excerpt.source_id+']'+(Number.isSafeInteger(excerpt.page)?' · Trang '+excerpt.page:''));
     add(quote,'blockquote',excerpt.text);
    }
   }
  }
  counter.textContent=(from+1===to?to:(from+1)+'–'+to)+' / '+claims.length;
  prev.disabled=page===0;next.disabled=to===claims.length;
 }
 function move(direction,current,other){
  page+=direction;renderPage();
  if(current.disabled)other.focus();
 }
 prev.addEventListener('click',()=>move(-1,prev,next));
 next.addEventListener('click',()=>move(1,next,prev));
 if(claims.length)renderPage();
 if(audit.truncated)add(detail,'p','Bản kiểm tra có giới hạn; còn nhận định chưa được liệt kê.');
}

// Derive a repair queue from the saved review, not from a second model call.
// A route is advisory: it never edits a draft, approves an effect or schedules a task.
// Keep the complete original warnings/witnesses in their existing detail panels.
const REPAIR_ROUTES=new Map([
 ['unknown_source_id',['oliver','Xác minh mã nguồn / trích dẫn']],
 ['conflicting_source_identity',['oliver','Giải quyết mã nguồn bị trùng']],
 ['source_missing_excerpt',['kai','Đối chiếu hoặc bổ sung đoạn trích']],
 ['numeric_line_without_source_id',['sofia','Tìm bằng chứng cho số liệu']],
 ['numeric_clause_without_source_id',['sofia','Tìm bằng chứng cho số liệu']],
 ['no_assigned_evidence',['sofia','Tìm bằng chứng cho nhận định']],
 ['no_cited_excerpt',['kai','Đối chiếu hoặc bổ sung đoạn trích']],
 ['not_found_in_cited_excerpts',['eva','Đối chiếu số liệu với nguồn']],
 ['numeric_context_requires_review',['eva','Đối chiếu số liệu với nguồn']],
 ['explicit_numeric_context_mismatch',['eva','Đối chiếu số liệu với nguồn']],
 ['same_wording_different_integer',['eva','Đối chiếu số liệu với nguồn']],
 ['different_statistical_quantity',['leo','Kiểm tra đại lượng và phương pháp thống kê']],
 ['different_statistical_comparator',['leo','Kiểm tra đại lượng và phương pháp thống kê']],
 ['different_explicit_sample_size',['leo','Kiểm tra đại lượng và phương pháp thống kê']],
 ['different_explicit_denominator',['leo','Kiểm tra đại lượng và phương pháp thống kê']],
 ['causal_inference_requires_review',['hugo','Đánh giá suy luận nhân quả']],
 ['semantic_support_not_established',['hugo','Đánh giá mức hỗ trợ về nội dung']],
 ['other_cited_excerpts_not_matched_verbatim',['hugo','Đánh giá mức hỗ trợ về nội dung']],
]);
const REPAIR_NAMES={oliver:'Oliver',kai:'Kai',sofia:'Sofia',eva:'Eva',leo:'Leo',hugo:'Hugo'};
export function repairTriage(report){
 const audit=report?.citation_audit,trace=report?.numeric_trace,claims=audit?.claim_audit;
 const validClaims=claims?.schema==='office.claim-attribution.v1'&&Array.isArray(claims.claims);
 const validAudit=Array.isArray(audit?.warnings),validTrace=Array.isArray(trace?.items);
 const groups=new Map();
 let limited=!validAudit||!validTrace||!validClaims||!!audit?.truncated||!!trace?.truncated||!!claims?.truncated||!!claims?.numeric_trace_truncated;
 function route(line,reason){
  if(!lineIsValid(line)){limited=true;return}
  if(reason==='verbatim_clause_in_cited_excerpt')return;
  const [agent,action]=REPAIR_ROUTES.get(reason)||['hugo','Rà soát cảnh báo chưa phân loại'];
  const key=agent+'|'+action;
  if(!groups.has(key))groups.set(key,{agent,action,lines:new Set()});
  groups.get(key).lines.add(line);
 }
 function reasons(line,values,fallback){
  if(Array.isArray(values)&&values.length){
   for(const code of values.slice(0,32))route(line,code);
   if(values.length>32)limited=true;
  }else route(line,fallback);
 }
 if(validAudit){
  if(audit.warnings.length>30||Number.isSafeInteger(audit.warning_lines)&&audit.warning_lines>audit.warnings.length)limited=true;
  for(const row of audit.warnings.slice(0,30))reasons(row?.line,row?.reasons,'unknown_warning');
 }
 if(validTrace){
  if(trace.items.length>24)limited=true;
  for(const row of trace.items.slice(0,24)){
   if(!lineIsValid(row?.line)){limited=true;continue}
   if(row.status==='literal_match')continue;
   route(row.line,row.status);
   // Additional explicit statistical mismatches need a method specialist.
   for(const code of Array.isArray(row.context_warnings)?row.context_warnings.slice(0,32):[]){
    if(REPAIR_ROUTES.get(code)?.[0]==='leo')route(row.line,code);
   }
  }
 }
 if(validClaims){
  if(claims.claims.length>120||Number.isSafeInteger(claims.claim_count)&&claims.claim_count>claims.claims.length)limited=true;
  for(const claim of claims.claims.slice(0,120)){
   if(!lineIsValid(claim?.line)){limited=true;continue}
   if(claim.verification_status==='supported')continue;
   const codes=Array.isArray(claim.reasons)?claim.reasons.filter(x=>x!=='verbatim_clause_in_cited_excerpt'):[];
   reasons(claim.line,codes,'unclassified_claim');
  }
 }
 return {groups:[...groups.values()].map(g=>({...g,lines:[...g.lines].sort((a,b)=>a-b)})),limited};
}
// Only an explicitly entered, local saved-source query can be staged here.
export function repairEvidenceRequest(group,query){
 if(!['sofia','kai'].includes(group?.agent)||typeof query!=='string')return null;
 query=query.trim();
 if(!query||query.length>180||/[\x00-\x1f\x7f]/.test(query)||!Array.isArray(group.lines)||!group.lines.length||!group.lines.every(lineIsValid))return null;
 const lines=group.lines.slice(0,8).join(', ');
 return {receiver:group.agent,tool:'evidence',parameters:{query},
  reason:('Rà soát bằng chứng · dòng '+lines+(group.lines.length>8?'…':'')).slice(0,120)};
}
function renderRepairTriage(container,report,options){
 const {groups,limited}=repairTriage(report);
 const panel=add(container,'section','');panel.className='harness-repair-triage';
 add(panel,'h5','Việc cần rà soát theo nhân sự');
 add(panel,'p',groups.length?groups.length+' nhóm việc từ checkpoint đã lưu.':'Không có cảnh báo được phân loại trong dữ liệu hiện có.');
 if(limited)add(panel,'p','Phạm vi kiểm tra chưa đầy đủ; có thể còn vấn đề chưa được liệt kê.');
 if(groups.length){
  const detail=reviewGroup(panel,'Xem phân công đề xuất ('+groups.length+' nhóm)');
  const list=add(detail,'ul','');
  for(const g of groups){
   const item=add(list,'li','');
   add(item,'strong',REPAIR_NAMES[g.agent]+' · '+g.action);
   add(item,'p','Dòng cần xem: '+g.lines.slice(0,30).join(', ')+(g.lines.length>30?' … (còn '+(g.lines.length-30)+' dòng)':''));
   if(['sofia','kai'].includes(g.agent)&&options?.canPrepareEvidence?.(g)){
    const form=add(item,'details','');form.className='harness-repair-form';
    add(form,'summary','Thêm bước tra cứu nội bộ');
    const label=add(form,'label','Truy vấn nguồn đã lưu (không gửi Internet)');
    const query=add(label,'input','');query.type='search';query.maxLength=180;query.placeholder='Nhập từ khóa cần đối chiếu';
    const save=add(form,'button','Lưu bước bổ sung · chưa chạy');save.type='button';save.disabled=true;
    add(form,'p','Chỉ lưu nhiệm vụ phụ thuộc checkpoint này. Vẫn phải xem trước dữ liệu và duyệt chạy riêng.');
    query.addEventListener('input',()=>{save.disabled=!repairEvidenceRequest(g,query.value)});
    save.addEventListener('click',()=>{
     const request=repairEvidenceRequest(g,query.value);
     if(!request||save.disabled)return;
     save.disabled=true;query.disabled=true;
     // Do not re-enable on an uncertain response. Reopen the current
     // checkpoint after reconciling workflow state before another attempt.
     options.prepareEvidence(request);
    });
   }
  }
  add(detail,'p','Dùng các đoạn trích và cảnh báo bên dưới để tạo yêu cầu sửa đúng đoạn. Mia chỉ sửa sau khi đối chiếu; Eva kiểm tra lại. Nếu ảnh hưởng kết luận hoặc phương pháp, cần rà soát các phần liên quan.');
 }
 add(panel,'p','Chỉ là gợi ý điều phối; chưa cấp quyền chạy, chưa sửa bản thảo và không xác nhận đủ điều kiện xuất bản.');
}

export function renderCheckpointReview(container,report,options){
 const audit=report?.citation_audit, trace=report?.numeric_trace;
 container.replaceChildren();
 if(!Array.isArray(audit?.warnings)&&!Array.isArray(trace?.items))return false;
 add(container,'p','Kiểm tra tự động chỉ đối chiếu mã trích dẫn và số liệu. Bản nháp vẫn cần người duyệt.');
 renderRepairTriage(container,report,options);
 if(Array.isArray(audit?.warnings)){
  const count=Number.isSafeInteger(audit.warning_lines)&&audit.warning_lines>=0?audit.warning_lines:null;
  const citations=reviewGroup(container,'Mã trích dẫn'+(count===null?'':' ('+count+' dòng cần xem)'));
  add(citations,'p',count===0?'Không phát hiện cảnh báo về mã trích dẫn.':
   count===null?'Cảnh báo về mã trích dẫn:':count+' dòng có cảnh báo về mã trích dẫn.');
  if(audit.warnings.length){
   const list=add(citations,'ul','');
   for(const row of audit.warnings.slice(0,30)){
    if(!lineIsValid(row?.line))continue;
    add(list,'li','Dòng '+row.line+': '+(labels(row.reasons,citationReasons)||'Cần rà soát thêm')+'.');
   }
  }
  if(audit.truncated||audit.warnings.length>30)add(citations,'p','Danh sách cảnh báo đã được giới hạn.');
 }
 if(Array.isArray(trace?.items)){
  const flagged=trace.items.filter(row=>lineIsValid(row?.line)&&typeof row.value==='string'&&row.status!=='literal_match').length;
  const numbers=reviewGroup(container,'Đối chiếu số liệu ('+flagged+' mục cần xem)');
  if(!trace.items.length)add(numbers,'p','Không có số liệu được ghi nhận trong lần rà soát này.');
  else{
   // Flag first, while keeping line numbers from the saved server checkpoint.
   const ordered=trace.items.slice(0,24).sort((a,b)=>Number(a?.status==='literal_match')-Number(b?.status==='literal_match'));
   const list=add(numbers,'ul','');
   for(const row of ordered){
    if(!lineIsValid(row?.line)||typeof row.value!=='string')continue;
    const why=labels(row.context_warnings,contextReasons);
    const item=add(list,'li','Dòng '+row.line+' · '+row.value+' — '+(traceStates.get(row.status)||'Cần rà soát thêm')+(why?' ('+why+')':'')+'.');
    for(const match of Array.isArray(row.matches)?row.matches.slice(0,2):[]){
     if(typeof match?.text!=='string'||typeof match.source_id!=='string')continue;
     add(item,'p','['+match.source_id+'] · Một phần đoạn trích đã lưu');
     add(item,'blockquote',match.text);
    }
   }
  }
  if(trace.truncated||trace.items.length>24)add(numbers,'p','Danh sách đối chiếu số liệu đã được giới hạn.');
 }
 renderClaims(container,audit?.claim_audit);
 return true;
}
