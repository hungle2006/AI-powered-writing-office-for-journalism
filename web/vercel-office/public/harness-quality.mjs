// Owner review of server-bound issues and paragraph scope in the existing desk.
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
const choose=(host,text,value)=>{const label=el('label',undefined,'hr-quality-choice'),input=el('input');input.type='checkbox';input.value=value;label.append(input,el('span',text));host.append(label);return input;};
export function createQualityAccess(shown,node,session,live,connected){
 const matches=({current,owner})=>!!owner&&owner===session&&connected()&&
  current?.workflow_id===shown.workflow_id&&current.version===shown.version&&
  current.nodes.some(n=>n.task_id===node.task_id&&n.version===node.version&&n.state==='completed');
 return {read:()=>matches(live()),write:()=>{
  const state=live();
  return matches(state)&&!state.controlBusy&&state.current.control==='queued'&&!state.current.execution_policy?.expired;
 }};
}
export function renderExcerptChoices(host,report,save){
 const root=el('section',undefined,'hr-quality'),inputs=[];
 root.append(el('h3','Chọn nguyên đoạn nguồn cho model'),el('p','Chọn tối đa 4 đoạn liên quan. Checkpoint nguồn giữ nguyên đầy đủ; chỉ những đoạn được chọn sẽ vào ngữ cảnh model. Chưa gọi AI.'));
 for(const [i,row] of report.options.entries()){
  const details=el('details');details.append(el('summary','Đoạn '+(i+1)+' · '+row.text.slice(0,100)),el('pre',row.text,'hr-quality-excerpt'),el('small','SHA đoạn: '+row.sha256));root.append(details);
  inputs.push(choose(root,'Chọn đoạn '+(i+1),String(i)));
 }
 const button=el('button','Dùng các đoạn đã chọn cho bản xem trước');button.type='button';
 button.onclick=()=>save(inputs.flatMap((input,i)=>input.checked?[report.options[i].selection]:[]));root.append(button);host.append(root);
}
export function renderRevisionDiff(host,node){
 if(!node.result?.revision||!node.input?.repair)return;
 // Match scientific_revision.paragraphs: Python strip skips NEL and C0 separators, not BOM.
 const box=el('details',undefined,'hr-quality'),parts=node.result.text.split(/\r?\n[ \t]*\r?\n/).filter(x=>/[^\u0009-\u000d\u001c-\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]/u.test(x));
 box.append(el('summary','Đối chiếu trước và sau · bản gốc được giữ nguyên'));
 for(const p of node.input.repair.paragraphs){const index=Number(p.paragraph_id.slice(1))-1;box.append(el('h4',p.paragraph_id+' · trước'),el('pre',p.text,'hr-quality-excerpt'),el('h4',p.paragraph_id+' · sau'),el('pre',parts[index]??'Chưa đọc được đoạn; cần đối chiếu thủ công.','hr-quality-excerpt'));}
 box.append(el('p','Phần ngoài đoạn đã chọn: '+(node.result.revision.unselected_content_preserved?'đã kiểm tra giữ nguyên':'chưa xác minh')+'. Phương pháp, tóm tắt và kết luận vẫn cần người duyệt.'));host.append(box);
}
export function renderRevisedDraftDownload(host,node,report,actions){
 const text=node.result?.text,sha=node.result?.revision?.result_draft_sha256;
 if(node.state!=='completed'||typeof text!=='string'||!text.trim()||!(/^[a-f0-9]{64}$/.test(sha))||
    report.review_id!==node.task_id||report.draft_id!==node.task_id||
    report.review_version!==node.version||report.draft_version!==node.version||
    report.quality?.draft_sha256!==sha||report.quality.publication_approved!==false)return;
 const root=el('div');
 root.append(el('h3','Tải bản nháp đã sửa'),el('p','Tải đúng nội dung đã lưu. Tệp vẫn là bản nháp, chưa được phê duyệt xuất bản.'));
 const consent=choose(root,'Tôi đã xem bản sửa và muốn tải bản nháp.','confirmed');
 const button=el('button','Tải Markdown (.md)');button.type='button';button.disabled=true;
 consent.onchange=()=>button.disabled=!consent.checked;
 button.onclick=()=>actions.run(async()=>{
  if(!consent.checked)return;
  const ensureCurrent=()=>{if(!actions.valid())throw Error('Checkpoint đã thay đổi. Mở lại bản sửa.');};
  ensureCurrent();
  const digest=new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(text)));
  const actual=Array.from(digest,b=>b.toString(16).padStart(2,'0')).join('');
  ensureCurrent();
  if(actual!==sha)throw Error('Checkpoint không khớp nội dung đã rà soát. Mở lại bản sửa.');
  if(!consent.checked)return;
  consent.checked=false;button.disabled=true;
  actions.download({filename:'manuscript-revised-draft.md',mime:'text/markdown;charset=utf-8',content:text});
 });
 root.append(button);host.append(root);
}
function issueEvidence(refs,targets,aliases){
 if(!Array.isArray(refs)||!refs.length)return null;
 const details=el('details'),list=el('ul');
 details.append(el('summary','Bằng chứng liên quan ('+refs.length+')'),list);
 for(const ref of refs){
  const item=el('li'),target=targets.get(ref)??aliases.get(ref);
  if(target){
   const button=el('button','Mở đoạn trích '+ref);
   button.type='button';
   button.onclick=()=>{target.details.open=true;target.summary.focus();};
   item.append(button);
  }else item.append(el('small',ref+' · không xác định được một đoạn trích đã lưu'));
  list.append(item);
 }
 return details;
}
export function renderQuality(host,report,actions,{readOnly=false}={}){
 const root=el('section',undefined,'hr-quality'),status=el('p','Chưa phê duyệt xuất bản. Khớp đoạn trích không xác minh ý nghĩa khoa học.');
 root.append(el('h3','Bảy cổng chất lượng'),status);
 const gates=el('ul',undefined,'hr-quality-gates');
 root.append(gates);
 root.append(el('h3',readOnly?'Vấn đề đã ghi nhận':'Chọn vấn đề cần sửa'));
 const issues=el('div'),issueInputs=[],targets=new Map(),aliases=new Map(),issueRows=[],issueTargets=new Map();
 for(const row of report.quality.issues){
  const box=el('div'),text=row.severity+' · '+row.assigned_agent+' · '+row.reason+' · dòng '+row.line+' · '+(row.paragraph_id||'chưa định vị');
  const input=readOnly?null:choose(box,text,row.issue_id);
  if(input){input.disabled=!row.paragraph_id;issueInputs.push(input);}
  else box.append(el('p',text));
  if(!input||input.disabled){box.tabIndex=-1;box.setAttribute('role','group');box.setAttribute('aria-label',row.reason+' · dòng '+row.line);}
  issueTargets.set(row.issue_id,input&&!input.disabled?input:box);
  issues.append(box);
  issueRows.push({row,box});
 }
 for(const g of report.quality.gates){
  const item=el('li');
  item.append(el('strong',g.name+' · '+g.status),el('p',g.checked_scope),el('small','Chưa kiểm tra: '+g.not_checked.join('; ')));
  const links=Array.isArray(g.issue_ids)?[...new Set(g.issue_ids)].filter(id=>issueTargets.has(id)):[];
  if(links.length){
   const button=el('button',links.length===1?'Đến vấn đề':'Đến vấn đề đầu tiên · '+links.length+' vấn đề');
   button.type='button';
   button.onclick=()=>issueTargets.get(links[0]).focus();
   const action=el('p');action.append(button);item.append(action);
  }
  gates.append(item);
 }
 root.append(issues);
 if(!issueRows.length)root.append(el('p','Chưa có vấn đề định vị được để tạo bản vá. Những mục cần người duyệt vẫn giữ nguyên.'));
 root.append(el('h3',readOnly?'Bằng chứng đã lưu':'Chọn bằng chứng đã lưu'));
 const evidence=el('div'),evidenceInputs=[];
 for(const row of report.evidence_packet.items){
  const details=el('details'),summary=el('summary',row.title||row.evidence_id),target={details,summary};
  targets.set(row.evidence_id,target);
  if(row.source_id&&!row.selection)aliases.set(row.source_id,aliases.has(row.source_id)?null:target);
  details.append(summary,el('pre',row.excerpt,'hr-quality-excerpt'),el('small','SHA đoạn trích: '+row.excerpt_sha256+' · DOI: '+(row.doi||'chưa có')+' · nghĩa khoa học: chưa kiểm tra'));
  evidence.append(details);
  if(!readOnly)evidenceInputs.push(choose(evidence,'Dùng đoạn trích '+row.evidence_id,row.evidence_id));
 }
 for(const {row,box} of issueRows){
  const detail=issueEvidence(row.evidence_references,targets,aliases);
  if(detail)box.append(detail);
 }
 root.append(evidence);
 if(readOnly){
  root.append(el('p','Chỉ đọc. Workflow không nhận bước sửa mới; kết quả đã lưu vẫn xem được.'));
  host.append(root);return root;
 }
 const label=el('label','Người sửa '),agent=el('select');for(const name of ['mia','emma'])agent.add(new Option(name.charAt(0).toUpperCase()+name.slice(1),name));label.append(agent);root.append(label);
 const preview=el('button','Xem phạm vi bản vá'),out=el('div'),consent=choose(root,'Tôi duyệt đúng các đoạn và bằng chứng đang hiển thị để lưu bước sửa; chưa gọi AI.','approved'),save=el('button','Lưu bước sửa vào Harness');preview.type=save.type='button';save.disabled=true;consent.disabled=true;
 let receipt=null;
 const invalidate=()=>{receipt=null;save.disabled=true;consent.checked=false;consent.disabled=true;out.replaceChildren();};
 for(const input of [...issueInputs,...evidenceInputs,agent])input.addEventListener('change',invalidate);
 preview.onclick=()=>actions.run(async()=>{
  invalidate();
  if(!actions.valid())throw Error('Checkpoint đã thay đổi. Mở lại kết quả.');
  const selected=issueInputs.filter(x=>x.checked).map(x=>x.value),rows=report.quality.issues.filter(x=>selected.includes(x.issue_id));
  const data={review_id:report.review_id,agent_id:agent.value,issue_ids:selected,paragraph_ids:[...new Set(rows.map(x=>x.paragraph_id))],evidence_ids:evidenceInputs.filter(x=>x.checked).map(x=>x.value)};
  const scoped=await actions.preview(data);
  if(!actions.valid())throw Error('Checkpoint đã thay đổi. Mở lại kết quả.');
  receipt={...scoped,data};
  for(const p of receipt.scope.paragraphs)out.append(el('h4',p.paragraph_id+' · SHA '+p.sha256),el('pre',p.text,'hr-quality-excerpt'));
  out.append(el('p','SHA bản nháp: '+receipt.scope.expected_draft_sha256),el('p','Sau khi lưu, dùng Xem trước và duyệt bước như các bước khác. Bản gốc được giữ nguyên; nội dung ngoài đoạn đã duyệt phải giữ nguyên.'));
  consent.disabled=false;
 });
 consent.onchange=()=>save.disabled=!receipt||!consent.checked;
 save.onclick=()=>actions.run(async()=>{if(!receipt||!consent.checked||!actions.valid())throw Error('Cần xem và duyệt lại phạm vi.');save.disabled=true;await actions.create({...receipt.data,scope_sha256:receipt.scope_sha256,version:receipt.workflow_version});receipt=null;consent.checked=false;});
 root.append(preview,out,save);host.append(root);return root;
}
