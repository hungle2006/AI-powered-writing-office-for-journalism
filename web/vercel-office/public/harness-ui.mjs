import {verifiedPublicationBytes} from './scientific-download.mjs?v=1';
import {takeHarnessGoal,workflowCloudLoginHref} from './harness-entry.mjs?v=workflow-return-1';
import {createQualityAccess,renderQuality,renderRevisionDiff,renderRevisedDraftDownload,renderExcerptChoices} from './harness-quality.mjs?v=archived-quality-1';
import {checkDraftCitations,renderDraftCitations,renderCheckpointReview,renderSavedExcerpts} from './harness-citation-review.mjs?v=repair-triage-2';
import {stateLabel,readyNodes,missingDraftEvidence,hasProgressingNodes,hasCurrentBackgroundClaim,samePollView,workflowOptionLabel,describeStreamFailure,freeRuntimeRows} from './harness-state.mjs?v=modal-browser-status-1';
const $=id=>document.getElementById('hr-'+id),uuid=()=>crypto.randomUUID();
let entry=takeHarnessGoal();
const offlineTools=new Set(['statistics','evidence','knowledge','review']);
const offlineReady=w=>readyNodes(w).filter(n=>offlineTools.has(n.tool)&&n.attempts===0&&!n.input.deps.length&&
 (n.tool!=='evidence'||Object.keys(n.input.parameters??{}).join(',')==='query'));
let offlinePreview=false,recoveryDraft=null,preparedRoleContext=false,preparedSkills=false,preparedHandoff=false;
const excerptSelections=new Map();let preparedSpans={};
let owner=null,projects=[],project=null,current=null,prepared=[],busy=false,memories=[],memory=null,download=null,clock=null,catalog=null,decisionStatus=null,controlBusy=false;
let workflowSummaries=new Map(),pollInFlight=false,historyWorkflow=null;
const channel=typeof BroadcastChannel==='function'?new BroadcastChannel('office-harness'):null;
const message=x=>$('status').textContent=x;
const paneButtons=[...document.querySelectorAll('[data-hr-pane]')];
function showPane(name,focus=false){
 for(const button of paneButtons){const active=button.dataset.hrPane===name;
  button.setAttribute('aria-pressed',String(active));$('panel-'+button.dataset.hrPane).hidden=!active;
 }
 if(focus)$('title-'+name).focus();
 schedulePoll();
}
for(const button of paneButtons)button.onclick=()=>showPane(button.dataset.hrPane);
const toolNames={native_search:'Tìm nguồn trong chỉ mục',statistics:'Tính thống kê',citation:'Kiểm tra DOI',search:'Tìm tài liệu Crossref',evidence:'Trích bằng chứng',knowledge:'Tra cứu kiến thức',review:'Rà soát bản nháp',publication:'Xuất bản nháp'};
const adviceTask='assisted_tool_advice',adviceTools=new Set(['native_search','evidence','knowledge','statistics','review','citation']);
const roleName=value=>typeof value==='string'?value.charAt(0).toUpperCase()+value.slice(1):'';
const deskElement=(tag,cls,value)=>{
 const node=document.createElement(tag);if(cls)node.className=cls;
 if(value!==undefined)node.textContent=value;
 return node;
};
const deskAction=(spec,key)=>((spec.parameters??spec.input?.parameters)?.registry==='render_arxiv'?'Tìm bài arXiv qua Render Free':toolNames[spec.tool])||(key===adviceTask?'Tư vấn chọn công cụ':spec.kind==='model'?'Xử lý bằng AI':key);
const deskStep=(index)=>'Bước '+String(index+1).padStart(2,'0');
const deskPosition=(index)=>String(index+1).padStart(2,'0');
function deskOrder(nodes){
 // The Worker can return rows in task-ID order. Order the view only, never the queue.
 const pending=[...nodes],ids=new Set(nodes.map(n=>n.task_id)),seen=new Set(),ordered=[];
 while(pending.length){
  const i=pending.findIndex(n=>(n.input?.deps||[]).every(id=>!ids.has(id)||seen.has(id)));
  if(i<0)return [...ordered,...pending]; // Still show every record if dependencies cannot be ordered.
  const [node]=pending.splice(i,1);seen.add(node.task_id);ordered.push(node);
 }
 return ordered;
}
function deskDependencies(spec,positions,peers){
 if(!Array.isArray(spec.deps)||!spec.deps.length)return 'Không có phụ thuộc';
 return 'Sau '+spec.deps.map(id=>{
  const index=positions.get(id),node=peers?.get(id);
  return (index===undefined?id:deskStep(index))+(node?' ('+stateLabel(node.state)+')':'');
 }).join(' · ');
}
const displayDate=new Intl.DateTimeFormat('vi-VN',{dateStyle:'short',timeStyle:'short'});
function backgroundStartDeadline(epoch){
 if(!Number.isSafeInteger(epoch)||epoch<=0||epoch>=8e12)return null;
 const date=new Date(epoch*1000),note=deskElement('small','hr-background-deadline');
 const time=deskElement('time','',displayDate.format(date));time.dateTime=date.toISOString();
 note.append('Hạn bắt đầu chạy nền: ',time,' (giờ thiết bị). Hạn này không dừng bước đã bắt đầu.');
 return note;
}
function deskTimeline(w,positions){
 const list=$('timeline');list.replaceChildren();
 const records=[...(w.events||[]),...w.nodes.flatMap(n=>(n.events||[]).map(e=>({...e,task_id:n.task_id})))].reverse()
  .sort((a,b)=>(b.timestamp||0)-(a.timestamp||0)).slice(0,18);
 for(const e of records){
  const when=Number.isFinite(e.timestamp)&&Math.abs(e.timestamp)<8e12
   ?displayDate.format(new Date(e.timestamp*1000)):'Không rõ thời điểm';
  const index=positions.get(e.task_id);
  const context=index===undefined?'Workflow':deskStep(index);
  const name=e.dispatch==='background'?'Đã nhận bước chạy nền':e.error_code==='outcome_unknown'?'Chưa xác định kết quả':stateLabel(e.state);
  const row=deskElement('li','hr-event');
  row.append(deskElement('strong','',context+' · '+name),deskElement('small','',when));list.append(row);
 }
 if(!records.length)list.append(deskElement('li','hr-event','Chưa có sự kiện đã lưu.'));
}
function deskPreview(batch){
 const summary=$('preview-summary');summary.replaceChildren();
 for(const {preview} of batch){
  const external=preview.external_request;
  const route=preview.payload?.primary;
  const row=deskElement('li','hr-preview-row');
  row.append(deskElement('strong','',roleName(preview.agent_id)+' · '+deskAction(preview,preview.task_id)),
   deskElement('small','',external?.destination?'Đích gửi: '+external.destination+(external.upstream?' → '+external.upstream:''):route?.provider
    ?'Kết nối đã hiển thị: '+[route.provider,route.model].filter(Boolean).join(' / '):preview.kind==='model'?'Xem kết nối trong dữ liệu chính xác':preview.kind==='tool'&&!['search','citation','native_search'].includes(preview.tool)?'Xử lý ngoại tuyến trong Harness':'Xem đích gửi trong dữ liệu chính xác'));
  if(typeof external?.public_value==='string')row.append(deskElement('small','','Dữ liệu gửi: '+external.public_value));
  summary.append(row);
 }
}
function renderPlan(){
 const summary=$('plan-summary'),empty=$('plan-empty'),count=$('plan-count');summary.replaceChildren();empty.hidden=false;count.hidden=true;
 let nodes;try{nodes=JSON.parse($('plan').value)}catch{nodes=null}
 if(!Array.isArray(nodes)||!nodes.length||nodes.some(n=>!n||typeof n.id!=='string'||typeof n.role!=='string')){
  empty.textContent=$('plan').value.trim()&&(!Array.isArray(nodes)||nodes.length)
   ?'Chưa đọc được các bước. Kiểm tra lại JSON trong mục nâng cao.'
   :'Chưa có bước đề xuất. Tạo đề xuất hoặc nhập kế hoạch trong mục nâng cao.';
  return false;
 }
 empty.hidden=true;count.hidden=false;count.textContent=nodes.length+' bước';
 const positions=new Map(nodes.map((n,i)=>[n.id,i]));
 for(const [index,n] of nodes.slice(0,24).entries()){
  const li=deskElement('li','hr-step-card');
  const detail=deskElement('div','hr-step-detail');
  detail.append(deskElement('strong','',roleName(n.role)+' · '+deskAction(n,n.id)),
   deskElement('small','',deskDependencies(n,positions)));
  const mode=deskElement('span','hr-pill',n.kind==='model'?'Model':n.kind==='tool'?'Công cụ':'Chưa rõ loại bước');
  li.append(deskElement('span','hr-step-index',deskPosition(index)),detail,mode);summary.append(li);
 }
 return nodes.length<=24;
}
let planValid=false;
function setPlan(nodes){$('background-primary').checked=false;$('plan').value=JSON.stringify(nodes,null,2);planValid=renderPlan()}
function resetKnowledgeSources(sources=[]){
 const el=$('knowledge-source');
 el.replaceChildren(new Option('Tất cả nguồn đã lưu',''));
 for(const [i,row] of sources.entries()){
  const id='S'+(i+1),title=(typeof row?.title==='string'&&row.title.trim())||'Nguồn chưa đặt tên';
  el.add(new Option(id+' · '+title,id));
 }
}
function invalidateKnowledgeDraft(scopedOnly){
 if(!planValid)return;
 if(JSON.parse($('plan').value).some(n=>n?.tool==='knowledge'&&(!scopedOnly||n.parameters?.source_ids))){
  setPlan([]);
  $('store-consent').checked=false;
  message('Phạm vi nguồn đã đổi. Tạo lại đề xuất trước khi lưu kế hoạch.');
 }
}
function renderTemplate(){
 const value=$('template').value,label=document.querySelector('label[for=hr-query]');
 const internal=['evidence','knowledge','research'].includes(value);
 $('query-field').hidden=!internal&&!['assisted','native_search','search','citation','ncbi_evidence','render_research'].includes(value);
 label.textContent=internal?'Truy vấn nội bộ dự án':value==='ncbi_evidence'?'PMCID công khai (NCBI)':value==='citation'?'DOI công khai':value==='assisted'?'Truy vấn công khai (nếu cần)':'Truy vấn công khai';
 $('query').placeholder=value==='assisted'&&catalog?.ncbi_evidence===true?'Từ khóa, DOI hoặc pmc-ncbi:PMC9992853':internal?'Chỉ tìm trong dự án đã chọn':'Chỉ gửi ra ngoài sau khi bạn xác nhận';
 $('knowledge-source-field').hidden=value!=='knowledge';
 $('knowledge-source').disabled=busy||controlBusy||!project?.sources?.length;
 $('values-field').hidden=value!=='statistics';$('format-field').hidden=value!=='publication';$('engine-field').hidden=value!=='model';
 const method=$('stat-method').value,grouped=['anova','chi_square','fisher_exact','kruskal_wallis','levene_median'].includes(method);
 const power=method==='normal_z_power_one_sample';
 $('power-fields').hidden=!power;
 $('stat-values').hidden=grouped||power;$('stat-table').hidden=!grouped;
 $('stat-pairs').hidden=grouped||power||['descriptive','holm','benjamini_hochberg'].includes(method);
}
const assistMessages={
 manual_goal_review:'Cần rà soát mục tiêu thủ công.',
 numeric_sample_required:'Nhập ít nhất hai số liệu thật.',
 explicit_research_goal_required:'Nêu rõ mục tiêu tìm tài liệu hoặc kiểm chứng.',
 followup_requires_native_search:'Vòng 2 cần truy vấn vòng 1 qua Native Search, không dùng với DOI hoặc truy vấn nội bộ.',
 invalid_ncbi_identifier:'Nhập đúng pmc-ncbi: rồi đến mã bài, ví dụ pmc-ncbi:PMC9992853.',
 ncbi_evidence_unavailable:'Đọc bài qua NCBI chưa bật; chưa gửi mã bài hay chuyển sang nguồn khác.',
 review_ncbi_excerpts_before_draft:'Chỉ đề xuất bước đọc NCBI. Hãy xem trích đoạn trước khi soạn nháp.',
 invalid_public_followup:'Nhập truy vấn vòng 2 có từ khóa, tối đa 180 ký tự.',
 followup_query_must_differ:'Truy vấn vòng 2 cần từ khóa khác vòng 1.',
 shorter_public_query_required:'Truy vấn công khai tối đa 180 ký tự.',
 explicit_search_input_required:'Nhập riêng truy vấn công khai hoặc truy vấn nội bộ.',
 structured_input_or_manual_plan_required:'Bổ sung dữ liệu có cấu trúc hoặc chọn luồng thủ công.',
 source_excerpts_required_for_draft:'Chỉ đề xuất soạn nháp từ trích đoạn, không từ metadata.',
 reviewed_draft_required_for_export:'Muốn tải bản nháp, hãy chọn soạn nháp từ trích đoạn và có bước rà soát.',
 pause:'Dừng ở checkpoint; không tự chạy lại.',
 evaluate_result:'Đang chờ kết quả của bước đã gửi.',
 propose_plan_update:'Thiếu nguồn phù hợp. Hãy sửa truy vấn và tạo kế hoạch mới; lịch sử cũ sẽ được giữ.',
 finish:'Đã ghi nhận kết quả. Không đồng nghĩa đã xác minh nội dung.',
 request_approval:'Bước tiếp theo vẫn cần xem và xác nhận dữ liệu.'
};
function numbers(value){const items=value.split(/[,;\n]/).map(x=>x.trim()).filter(Boolean);if(items.some(x=>!/^[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?$/i.test(x)||!Number.isFinite(Number(x))))throw Error('Chỉ nhập số hữu hạn, dùng dấu chấm cho phần thập phân.');return items.map(Number)}
function assistStatus(value){
 $('assist-note').textContent=value;$('observation-box').hidden=!value;
 if(!value){$('observations').replaceChildren();$('tool-advice-result').hidden=true;$('tool-advice-use').onclick=null;}
}
const observationLabels={retrieved_unverified:'Đã truy xuất, chưa kiểm chứng',metadata_only:'Chỉ có dữ liệu mô tả tài liệu',
 tool_suggestion_advisory_only:'Chỉ tư vấn, chưa chạy công cụ',computed_statistics:'Đã tính thống kê',unreviewed_draft:'Bản nháp chờ duyệt',unreviewed_output:'Kết quả chờ người duyệt',no_result:'Chưa có kết quả'};
const gapLabels={repeated_indexed_excerpt:'Vòng 2 chỉ lặp trích đoạn đã lưu; không bổ sung nguồn mới',
 conflicting_indexed_excerpt:'Cùng mã trích đoạn nhưng bản ghi nguồn khác nhau; cần đối chiếu trước khi viết',
 no_matching_evidence:'Không có trích đoạn phù hợp',no_matching_metadata:'Không có hồ sơ phù hợp',
 human_review_required:'Cần người duyệt',indexed_checkpoint_requires_review:'Cần xem lại trích đoạn đã lưu',
 excerpt_citation_review_required:'Cần đối chiếu lại trích dẫn',read_checkpoint_no_replay:'Xem lỗi đã lưu, không tự chạy lại'};
function renderObservations(rows){
 const list=$('observations');list.replaceChildren();
 for(const row of rows){
  const li=document.createElement('li'),title=document.createElement('strong'),note=document.createElement('small');
  title.textContent=[roleName(row.agent_id),toolNames[row.tool]||row.task_id].filter(Boolean).join(' · ');
  note.textContent=[observationLabels[row.category]||stateLabel(row.state),...(row.missing||[]).map(key=>gapLabels[key]).filter(Boolean)].join(' · ');
  li.append(title,note);
  const context=row.context_metrics, usage=row.token_usage||{};
  if(context?.schema==='office.handoff.v1'){
   const detail=document.createElement('small');
   const bytes=Number.isSafeInteger(context.previous_model_context_bytes)&&Number.isSafeInteger(context.compiled_context_bytes)
    ? 'Ngữ cảnh: '+context.previous_model_context_bytes+' → '+context.compiled_context_bytes+' byte (không phải token)' : '';
   const tokens=Number.isSafeInteger(usage.prompt_tokens)&&Number.isSafeInteger(usage.completion_tokens)
    ? 'Model báo: '+usage.prompt_tokens+' token vào · '+usage.completion_tokens+' token ra' : 'Chưa có số token từ nhà cung cấp';
   detail.textContent=[bytes,tokens].filter(Boolean).join(' · ');
   li.append(detail);
  }
  const audit=row.indexed_excerpt_review;
  if(audit){
   const text=document.createElement('small');
   text.textContent=[audit.matching_reference?'Có mã trích đoạn khớp':'Không có mã trích đoạn khớp',
    audit.warning_lines+' dòng cần rà soát',...(audit.numbers||[]).map(n=>n.value+': '+(n.status==='literal_match'?'khớp nguyên văn':'cần đối chiếu'))].join(' · ');
   li.append(text);
  }
  list.append(li);
 }
}

function renderToolAdvice(suggestion){
 const result=$('tool-advice-result'),use=$('tool-advice-use');
 const workflow=current?.workflow_id;
 result.hidden=!catalog?.tool_advice||suggestion?.schema!=='office.harness-tool-advice.v1'||suggestion.execution!==false;
 use.hidden=true;use.onclick=null;
 if(result.hidden)return;
 const tool=suggestion.tool;
 const status={no_suggestion:'Model chưa chọn được công cụ.',not_available:'Công cụ đề xuất không khả dụng cho workflow này.',
  unverified_checkpoint:'Không xác minh được bản ghi của lần tư vấn.',invalid_output:'Kết quả không đúng định dạng cho phép.'};
 $('tool-advice-summary').textContent='Chưa chạy công cụ. '+(suggestion.status==='suggested'&&adviceTools.has(tool)
  ? 'Đề xuất: '+toolNames[tool]+'. Kiểm tra dữ liệu và xác nhận riêng trước khi chạy.'
  : status[suggestion.status]||'Không có đề xuất hợp lệ.');
 if(suggestion.status!=='suggested'||!adviceTools.has(tool))return;
 const option=[...$('template').options].find(item=>item.value===tool);
 if(!option||option.disabled)return;
 use.hidden=false;
 use.onclick=()=>{
  if(current?.workflow_id!==workflow||!owner||busy||!catalog?.tool_advice)return;
  clearPrepared();setPlan([]);recoveryDraft=null;
  $('goal').value=current.goal;$('template').value=tool;
  for(const field of ['query','public-followup','project-query','assist-values','values'])$(field).value='';
  for(const check of ['decision-consent','run-consent','store-consent','background-primary','assist-draft','assist-export'])$(check).checked=false;
  showPane('plan',true);controls();
  message('Đã chọn công cụ. Hãy nhập dữ liệu và tạo kế hoạch riêng; chưa chạy công cụ.');
 };
}

async function api(action,data={}){
 const r=await fetch('/api/cloud',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,expected_owner:owner,...data})});
 let value;try{value=await r.json()}catch{throw Error('Phản hồi chưa xác minh; đọc lại workflow, không tự chạy lại.')}
 if(!r.ok){if(r.status===401){$('role-context').checked=false;owner=null;$('workspace').hidden=true;$('login').hidden=false}throw Object.assign(Error(value.error||'HTTP '+r.status),{status:r.status})}return value;
}
const runtime=(action,data={})=>api('ai_account_harness_'+action,data);
function clearPrepared(){preparedSpans={};offlinePreview=false;preparedRoleContext=false;preparedSkills=false;preparedHandoff=false;prepared=[];$('preview-box').hidden=true;$('preview').textContent='';$('preview-summary').replaceChildren();$('run-consent').checked=false;controls()}
function controls(){
 const enabled=!!owner&&!busy&&!!catalog?.enabled,canControl=!!owner&&!!catalog?.enabled&&!controlBusy;
 $('offline-batch').disabled=!enabled||current?.control!=='queued'||current.execution_policy?.expired||!offlineReady(current).length;
 $('run-offline').hidden=!offlinePreview;
 $('run-offline').disabled=!enabled||!offlinePreview||!prepared.length||!$('run-consent').checked;
 $('run').hidden=offlinePreview||!prepared.length;
 $('run-approval').hidden=!prepared.length;
 const background=current?.control==='queued'&&!offlinePreview&&prepared.length===1&&
   prepared[0].background?.protocol==='office.harness-background.v1'&&prepared[0].background.job_version===current.version;
 $('run-background').hidden=!background;
 $('run-background').disabled=!enabled||!background||!$('run-consent').checked;
 if(background)$('run-background').textContent=prepared[0].preview.kind==='model'?'Xác nhận chạy nền · AI':'Xác nhận chạy nền · Thống kê';
 $('role-context-row').hidden=!catalog?.role_context;
 $('role-context').disabled=!enabled||!current;
 $('use-skills').disabled=!enabled||!current;$('use-handoff').disabled=!enabled||!current;
 $('assist-review').disabled=!enabled||!current;
 $('revision-box').hidden=!catalog?.assisted||!current||current.nodes.some(n=>n.task_id===adviceTask);
 $('append').disabled=!enabled||current?.control!=='queued'||current.execution_policy?.expired||!$('revision-reason').value.trim()||current.revisions?.length>=3;
 $('assist-inputs').hidden=!catalog?.assisted||$('template').value!=='assisted';
 renderTemplate();
 $('project').disabled=busy||controlBusy;$('list').disabled=busy||controlBusy;
 for(const name of ['create','suggest','memory-save'])$(name).disabled=!enabled;
 $('refresh').disabled=busy;
 $('create').disabled=!enabled||!project||!$('store-consent').checked||!$('goal').value.trim()||!planValid;
 let hasModel=false;
 if(planValid)try{hasModel=JSON.parse($('plan').value).some(n=>n.kind==='model')}catch{}
 const primaryOnlyReady=catalog?.background_model_primary_only===true&&hasModel;
 $('background-primary-row').hidden=!primaryOnlyReady;
 $('background-primary').disabled=!enabled||!primaryOnlyReady;
 $('memory-fields').hidden=!project;
 $('memory-project').textContent=project?'Dự án: '+project.topic:'Chọn dự án trong Lập kế hoạch để mở ghi nhớ.';
 $('run-consent').disabled=!enabled||!prepared.length;$('run').disabled=!enabled||!prepared.length||!$('run-consent').checked;
 $('pause').disabled=!canControl||!current||current.control!=='queued'||current.state==='completed';$('resume').disabled=!canControl||current?.control!=='paused';$('cancel').disabled=!canControl||!current||['completed','cancelled'].includes(current.state);
 $('batch').disabled=!enabled||current?.control!=='queued'||current.execution_policy?.expired||!readyNodes(current).length;
 $('memory-delete').disabled=!enabled||!memory||!$('memory-consent').checked;$('memory-save').disabled=!enabled||!project||!$('memory-consent').checked;
 for(const row of $('nodes').children)for(const b of row.querySelectorAll('button'))b.disabled=!enabled||(b.dataset.ready==='false');
}
async function locked(fn){if(busy)return;busy=true;controls();const notice=setTimeout(()=>message('Vẫn đang chờ kết quả; yêu cầu không bị hủy và không tự gửi lại.'),12000);try{await fn();channel?.postMessage({type:'changed'})}catch(e){message(e.message)}finally{clearTimeout(notice);busy=false;controls()}}
function putProjects(r,chosen){projects=r.projects||[];$('project').replaceChildren(new Option('Chọn dự án',''));for(const p of projects)$('project').add(new Option(p.topic+' · r'+p.revision,p.id));$('project').value=chosen||'';}
async function chooseProject(){clearPrepared();invalidateKnowledgeDraft(true);resetKnowledgeSources();if(current&&current.project_id!==$('project').value){current=null;clearResult();clearRevision();$('list').value='';render()}project=null;memory=null;memories=[];$('memory-list').replaceChildren(new Option('Ghi nhớ mới',''));$('memory-list').onchange();const id=$('project').value;if(!id){$('project-note').textContent='Tạo và lưu dự án trong Cloud trước khi lập kế hoạch.';return}project=(await api('get',{id})).project;resetKnowledgeSources(project.sources);$('project-note').textContent='Phiên bản '+project.revision+' · '+(project.sources?.length||0)+' nguồn đã lưu. Khi dữ liệu đổi, cần lập workflow mới.';await loadMemory();controls()}
async function loadMemory(){if(!project)return;memories=(await runtime('memory_list',{project_id:project.id})).memories;$('memory-list').replaceChildren(new Option('Ghi nhớ mới',''));for(const m of memories)$('memory-list').add(new Option(m.title+' · '+m.scope,m.memory_id))}
function putList({workflows}){
 const list=$('list'),chosen=current?.workflow_id||list.value;
 workflowSummaries=new Map(workflows.map(row=>[row.workflow_id,row]));
 list.replaceChildren(new Option('Chọn workflow',''));
 for(const row of workflows)list.add(new Option(workflowOptionLabel(row,current),row.workflow_id));
 list.value=chosen||'';
}
function refreshListLabels(){
 for(const option of $('list').options){
  const row=workflowSummaries.get(option.value);
  if(!row)continue;
  const label=workflowOptionLabel(row,current);
  if(option.text!==label)option.text=label;
 }
}
async function loadList(){putList(await runtime('list'))}
function clearResult(){
 assistStatus('');
 $('result-heading').textContent='Kết quả bước';
 $('result-summary').textContent='Chọn một bước để xem kết quả đã lưu.';
 const body=$('result');
 body.classList.remove('harness-prose');body.hidden=true;body.textContent='';
 $('result-detail').hidden=true;$('result-detail').open=false;$('result-data').textContent='';
 $('events').textContent='';
 $('citation-review').hidden=true;$('citation-review-content').replaceChildren();
 $('saved-excerpts').hidden=true;$('saved-excerpts-content').replaceChildren();
 $('task-link').hidden=true;download=null;$('download').hidden=true;
}
function showTechnicalResult(data){
 $('result-data').textContent=JSON.stringify(data,null,2);
 $('result-detail').hidden=false;
}
function summarizeResult(node,result){
 if(!result)return '';
 const scientific=result.scientific;
 if(scientific?.registry==='render_arxiv'&&Array.isArray(scientific.records)){
  return 'arXiv qua Render Free: '+scientific.records.length+' ứng viên · chỉ có tiêu đề và liên kết, chưa đọc hoặc kiểm chứng.';
 }
 if(node.tool==='citation'&&scientific?.registry==='crossref'&&Array.isArray(scientific.editorial_updates?.notices)){
  const updates=scientific.editorial_updates;
  const applied=updates.notices.filter(row=>row.direction==='updated_by');
  const retractions=applied.filter(row=>['retraction','partial_retraction','retraction_with_replacement'].includes(row.type)).length;
  return 'Metadata DOI · '+(retractions?'Có thông báo thu hồi liên quan tới tài liệu này.'
   :updates.notices.length?'Có thông báo biên tập, xem chi tiết để phân biệt tài liệu được cập nhật.':'Không thấy thông báo trong phản hồi này.')+
   (updates.limited?' Dữ liệu thông báo có giới hạn.':'')+' Không xác nhận tình trạng hiện tại.';
 }
 if(node.tool==='statistics'&&scientific){
  if(scientific.method==='normal_z_power_one_sample_two_sided'&&Number.isFinite(scientific.power_estimate)){
   return 'Power dự kiến: '+(scientific.power_estimate*100).toLocaleString('vi-VN',{maximumFractionDigits:4})+
    '% · Cỡ mẫu dự kiến: '+scientific.planned_sample_size+' · Không phải kết quả quan sát.';
  }
  const metrics=[['Số quan sát','n'],['Trung bình','mean'],['Trung vị','median'],['Phương sai mẫu','sample_variance'],['Spearman ρ','spearman_rho'],['Cohen d','cohen_d'],['Mann–Whitney U','u_statistic'],['Wilcoxon W','w_statistic'],['p-value','p_value']]
   .filter(([,key])=>Number.isFinite(scientific[key]))
   .map(([label,key])=>label+': '+scientific[key]);
  if(Array.isArray(scientific.adjusted_p_values))return 'p-value đã hiệu chỉnh: '+scientific.adjusted_p_values.length+' giá trị · xem chi tiết kết quả để đọc đủ.';
  return metrics.join(' · ');
 }
 if(node.tool==='knowledge'&&Array.isArray(scientific?.matches)){
  const scope=Array.isArray(scientific.source_scope)?'Nguồn '+scientific.source_scope.join(', ')+' · ':'';
  return scope+(scientific.matches.length?'Đã tìm thấy '+scientific.matches.length+' trích đoạn; chưa kiểm chứng nội dung.':'Không tìm thấy trích đoạn phù hợp.');
 }
 if(node.tool==='native_search'&&Array.isArray(result.native_search?.packet?.sources)){
  const count=result.native_search.packet.sources.length;
  return count?'Đã truy xuất '+count+' trích đoạn trong chỉ mục công khai. Chưa kiểm chứng nội dung.':'Không tìm thấy trích đoạn phù hợp trong chỉ mục.';
 }
 if(node.task_id===adviceTask&&result.text)return 'Bản ghi tư vấn; chưa có công cụ nào được chạy.';
 if(node.kind==='model'&&result.text)return 'Bản nháp chờ duyệt, chưa xuất bản.';
 return '';
}
function repairEvidenceOptions(node){
 const shown=current,session=owner,taskVersion=node.version;
 const valid=()=>!!owner&&session===owner&&!controlBusy&&!!catalog?.enabled&&!!catalog.assisted&&
  current?.workflow_id===shown?.workflow_id&&current.version===shown.version&&current.control==='queued'&&
  !current.execution_policy?.expired&&project?.id===current.project_id&&project.revision===current.project_revision&&
  current.nodes.length<8&&(current.revisions?.length||0)<3&&
  current.nodes.some(n=>n.task_id===node.task_id&&n.version===taskVersion&&n.role===node.role&&n.state==='completed'&&n.tool==='review')&&
  catalog.tools?.some(t=>t.tool_id==='evidence'&&t.available===true);
 const allowed=agent=>['sofia','kai'].includes(agent)&&agent!==node.role&&catalog.roles?.some(r=>r.agent_id===agent&&r.tools.includes('evidence'));
 return {canPrepareEvidence:g=>!busy&&valid()&&allowed(g.agent),
  prepareEvidence:request=>locked(async()=>{
   if(!valid()||!allowed(request.receiver)||$('citation-review').hidden)throw Error('Checkpoint hoặc quyền đã thay đổi. Đọc lại workflow trước khi giao việc.');
   clearPrepared();
   const response=await runtime('delegate',{workflow_id:shown.workflow_id,version:shown.version,
    revision_id:uuid(),sender:node.role,receiver:request.receiver,source_task_id:node.task_id,
    tool:'evidence',parameters:request.parameters,reason:request.reason,consent:true,free:true});
   if(!response.appended||!response.receipt?.task_id)throw Error('Chưa xác minh đã lưu bước. Đọc lại workflow, không gửi lại.');
   await refreshCurrent();clearResult();
   message('Đã lưu bước tra cứu nội bộ cho '+roleName(request.receiver)+'. Chọn bước mới để xem trước và duyệt; chưa gọi AI hoặc chạy công cụ.');
  })};
}
function showCitationReview(node,result,isDraft){
 const container=$('citation-review-content'),heading=$('citation-review-heading');
 if(isDraft){
  renderDraftCitations(container,checkDraftCitations(result.text,node,current,project));
  heading.textContent='Đối chiếu trích dẫn trước khi duyệt';
 }else if(node.tool==='review'&&renderCheckpointReview(container,result?.scientific,repairEvidenceOptions(node))){
  heading.textContent='Kết quả đối chiếu của Eva';
 }else return false;
 $('citation-review').hidden=false;
 renderRevisionDiff(container,node);
 if((node.tool==='review'||result?.revision)&&node.state==='completed'){
  const shown=current,session=owner,load=deskElement('button','', 'Mở bảy cổng chất lượng');load.type='button';
  const access=createQualityAccess(shown,node,session,()=>({current,owner,controlBusy}),()=>load.isConnected);
  load.onclick=()=>locked(async()=>{
   if(!access.read())throw Error('Checkpoint đã thay đổi. Mở lại kết quả.');
   const report=await runtime('quality',{workflow_id:shown.workflow_id,review_id:node.task_id});
   if(!access.read()||report.workflow_version!==shown.version)throw Error('Checkpoint đã thay đổi. Mở lại kết quả.');
   load.disabled=true;
   const quality=renderQuality(container,report,{valid:access.write,run:locked,
    preview:data=>runtime('repair_preview',{workflow_id:shown.workflow_id,...data}),
    create:async data=>{clearPrepared();const r=await runtime('repair_create',{workflow_id:shown.workflow_id,revision_id:uuid(),...data,consent:true,free:true});if(!r.appended)throw Error('Chưa xác minh đã lưu; đọc lại workflow, không gửi lại.');$('role-context').checked=false;$('use-handoff').checked=false;await refreshCurrent();clearResult();message('Đã lưu bước sửa theo đoạn. Chọn bước mới để xem trước và duyệt gọi AI.');}},{readOnly:!access.write()});
   if(result?.revision)renderRevisedDraftDownload(quality,node,report,{valid:access.read,run:locked,download:saveFile});
  });container.append(load);
 }
 return true;
}
function showResult(node){
 clearResult();
 const result=node.result, body=$('result'), text=typeof result?.text==='string'?result.text:'';
 const isDraft=node.kind==='model'&&node.task_id!==adviceTask&&!!text;
 $('result-heading').textContent=roleName(node.role)+' · '+deskAction(node,node.task_id);
 const hasReview=showCitationReview(node,result,isDraft);
 const hasExcerpts=node.state==='completed'&&renderSavedExcerpts($('saved-excerpts-content'),node.tool,result);
 $('saved-excerpts').hidden=!hasExcerpts;
 $('result-summary').textContent=describeStreamFailure(node)||summarizeResult(node,result)||
  (hasExcerpts?'Chỉ đối chiếu nguồn đã lưu, chưa kiểm chứng nội dung.':
   node.state==='completed'&&node.tool==='review'&&hasReview
   ?'Đối chiếu đã lưu. Bản nháp vẫn cần người duyệt.':stateLabel(node.state));
 if(text){
  body.textContent=text;body.classList.toggle('harness-prose',isDraft);body.hidden=false;
 }else showTechnicalResult(result||{state:node.state,error_code:node.error_code});
 $('events').textContent=JSON.stringify(node.events,null,2);
 $('task-link').hidden=!isDraft||!!node.input.repair;
 const selectedWorkflow=current?.workflow_id,selectedOwner=owner;
 download=node.state==='completed'&&result?.scientific?.operation==='publication'?{
  file:result.scientific,
  valid:()=>!!owner&&owner===selectedOwner&&current?.workflow_id===selectedWorkflow&&
   current.nodes.some(n=>n.task_id===node.task_id&&n.version===node.version&&n.state==='completed'),
 }:null;
 $('download').hidden=!download;
}
function setCurrent(w){if(!current||current.workflow_id!==w.workflow_id||w.version>=current.version)current=w}
function freshResearchDraft(node){
 if(!missingDraftEvidence(current,node)||!project||project.id!==current.project_id||!catalog?.assisted)return;
 const publicLookup=current.nodes.some(n=>node.input.deps.includes(n.task_id)&&n.tool==='native_search');
 recoveryDraft=catalog.recovery&&publicLookup&&current.nodes.length===3
  ?{id:current.workflow_id,project:project.id,revision:project.revision,goal:current.goal}:null;
 clearPrepared();setPlan([]);$('goal').value=current.goal;$('template').value='assisted';
 for(const field of ['query','public-followup','project-query','assist-values'])$(field).value='';
 for(const check of ['decision-consent','run-consent','store-consent'])$(check).checked=false;
 $('assist-draft').checked=true;
 $('assist-export').checked=current.nodes.some(n=>n.tool==='publication'&&n.input.deps.includes('review'));
 showPane('plan',true);controls();$(publicLookup?'query':'project-query').focus();
 message('Nhập truy vấn khác rồi tạo đề xuất mới. Workflow cũ được giữ nguyên; chưa tìm nguồn hoặc gọi AI.');
}
function render(){
 refreshListLabels();
 const revisions=$('revisions');revisions.replaceChildren();for(const r of current?.revisions||[]){const li=document.createElement('li');li.textContent='Lần '+r.version+' · '+r.reason+' · '+r.task_id;revisions.append(li)}
 const previous=$('progress').parentElement.querySelector('.harness-previous-workflow');
 previous?.remove();
 const parent=current?.recovery?.parent_workflow_id;
 if(typeof parent==='string'&&/^[a-f0-9-]{36}$/.test(parent)){
  const link=document.createElement('a');link.className='harness-previous-workflow';
  link.textContent='Xem workflow gốc (truy vấn không có trích đoạn)';
  link.href='./harness.html?workflow='+encodeURIComponent(parent);$('progress').after(link);
 }
 const list=$('nodes'),bar=$('progress-bar');list.replaceChildren();$('run-body').hidden=!current;bar.hidden=!current;
 if(!current){$('progress').textContent='Chọn một workflow đã lưu, hoặc lập kế hoạch mới.';schedulePoll();controls();return}
 bar.max=Math.max(1,current.progress.total);bar.value=current.progress.completed;
 $('progress').textContent=current.goal+' · '+stateLabel(current.state)+' · '+current.progress.completed+'/'+current.progress.total+' bước đã hoàn tất kết quả · r'+current.project_revision+(current.execution_policy?.expired?' · Hết hạn bắt đầu bước mới':current.execution_policy?' · Tối đa 8 bước, 3 lần gọi model, không tự gửi lại':'');
 $('events').textContent=JSON.stringify(current.events,null,2);const ready=new Set((current.execution_policy?.expired?[]:readyNodes(current)).map(n=>n.task_id));
 const steps=deskOrder(current.nodes),positions=new Map(steps.map((n,i)=>[n.task_id,i]));
 const peers=new Map(steps.map(n=>[n.task_id,n]));
 deskTimeline(current,positions);
 for(const [index,n] of steps.entries()){
  const li=deskElement('li','hr-step-card hr-run-card');
  const step=deskElement('div','hr-run-card-main');
  const detail=deskElement('div','hr-step-detail');
  const missing=missingDraftEvidence(current,n),unknown=n.error_code==='outcome_unknown';
  const backgroundWaiting=n.state==='waiting_approval'&&Number.isFinite(n.background_expires_at);
  const backgroundActive=hasCurrentBackgroundClaim(n);
  const name=missing?'Chờ trích đoạn phù hợp':unknown?'Chưa xác định kết quả':backgroundWaiting
   ?'Đã duyệt · Chờ chạy nền':backgroundActive?'Đã nhận bước chạy nền · '+stateLabel(n.state):stateLabel(n.state);
  const status=deskElement('span','hr-pill',name);
  status.dataset.tone=unknown||n.state==='failed'||n.state==='retryable_error'?'attention':n.state==='completed'?'done':backgroundWaiting||n.state==='waiting_approval'?'approval':'neutral';
  const target=n.kind==='model'?[n.input.route?.primary?.provider,n.input.route?.primary?.model].filter(Boolean).join(' / '):'';
  detail.append(deskElement('strong','',roleName(n.role)+' · '+deskAction(n,n.task_id)),
   deskElement('small','',deskDependencies(n.input,positions,peers)));
  if(target)detail.append(deskElement('small','','Kết nối đã cấu hình: '+target));
  const deadline=backgroundWaiting?backgroundStartDeadline(n.background_expires_at):null;
  if(deadline)detail.append(deadline);
  if(n.error_code)detail.append(deskElement('small','hr-error-note',unknown?'Không tự gửi lại khi chưa biết kết quả.':'Mã trạng thái: '+n.error_code));
  step.append(deskElement('span','hr-step-index',deskPosition(index)),detail,status);
  const actions=deskElement('div','harness-actions hr-step-actions');
  const view=deskElement('button','','Xem checkpoint'),preview=deskElement('button','','Xem dữ liệu bước');
  view.type=preview.type='button';
  view.onclick=()=>{showResult(n);$('result-heading').focus()};
  preview.dataset.ready=String(ready.has(n.task_id)&&current.control==='queued');
  preview.onclick=()=>locked(()=>prepare([n]));
  actions.append(view,preview);
  if(n.kind==='model'&&!n.input.repair&&n.input.deps.length){
   const select=deskElement('button','','Chọn đoạn bằng chứng');select.type='button';select.dataset.ready=String(ready.has(n.task_id)&&current.control==='queued');
   select.onclick=()=>locked(async()=>{
    const shown=current,session=owner,report=await runtime('evidence_options',{workflow_id:shown.workflow_id,task_id:n.task_id});
    clearResult();$('result-heading').textContent='Ngữ cảnh nguồn · '+roleName(n.role);$('citation-review').hidden=false;
    renderExcerptChoices($('citation-review-content'),report,spans=>{
     if(spans.length>4){message('Chọn tối đa 4 nguyên đoạn nguồn.');return;}
     if(owner!==session||current.workflow_id!==shown.workflow_id||current.version!==shown.version){message('Workflow đã đổi; chọn lại nguồn.');return;}
     clearPrepared();const key=shown.workflow_id+':'+n.task_id;if(spans.length)excerptSelections.set(key,{owner:session,spans});else excerptSelections.delete(key);
     if(spans.length)$('role-context').checked=true;
     message(spans.length?'Đã chọn '+spans.length+' đoạn cho bản xem trước. Nguồn gốc giữ nguyên; chưa gọi AI.':'Đã bỏ chọn đoạn; bản xem trước sẽ dùng ngữ cảnh nguồn đầy đủ.');
    });
   });actions.append(select);
  }
  if(missing&&catalog?.assisted){
   const recover=deskElement('button','','Tạo kế hoạch với truy vấn khác');recover.type='button';recover.onclick=()=>freshResearchDraft(n);actions.append(recover);
  }
  if(!current.execution_policy&&n.kind==='tool'&&['statistics','knowledge','evidence','review','publication'].includes(n.tool)&&['failed','retryable_error'].includes(n.state)&&n.result&&n.attempts<3&&!unknown){const retry=document.createElement('button');retry.textContent='Chuẩn bị chạy lại công cụ ngoại tuyến';retry.onclick=()=>locked(async()=>{clearPrepared();await runtime('retry',{workflow_id:current.workflow_id,task_id:n.task_id,version:n.version,consent:true});await refreshCurrent();message('Đã đặt lại công cụ ngoại tuyến; xem và xác nhận dữ liệu để chạy lại. Tối đa 3 lần.');});actions.append(retry)}
  li.append(step,actions);list.append(li);
 }
 schedulePoll();controls();
}
const canPoll=()=>owner&&!document.hidden&&!$('panel-run').hidden&&hasProgressingNodes(current);
function schedulePoll(onReturn=false){
 if(clock!==null)clearTimeout(clock);
 clock=null;
 if(pollInFlight||!canPoll())return;
 // A returning tab reads one active checkpoint immediately. The same timer
 // and in-flight guard then restore the normal cadence without extra reads.
 clock=setTimeout(async()=>{
  clock=null;
  if(!canPoll())return;
  if(busy||controlBusy||prepared.length){schedulePoll();return}
  const shown=current,session=owner;
  const stillWatching=()=>session===owner&&current===shown&&canPoll()&&!busy&&!controlBusy&&!prepared.length;
  pollInFlight=true;
  try{
   const {workflow}=await runtime('get',{workflow_id:shown.workflow_id});
   if(!stillWatching())return;
   if(!samePollView(shown,workflow)){
    setCurrent(workflow);render();
   }
  }catch(e){
   if(stillWatching())message(e.message);
  }finally{pollInFlight=false;schedulePoll()}
 },onReturn?0:30000);
}
async function refreshCurrent(){
 if(!current)return loadList();
 const session=owner,id=current.workflow_id;
 // Both requests are read-only and start only after the preceding operation.
 const detail=runtime('get',{workflow_id:id});
 const list=runtime('list').then(value=>({value}),error=>({error}));
 const stillCurrent=()=>owner&&owner===session&&current?.workflow_id===id;
 try{
  const {workflow}=await detail;
  if(stillCurrent()){setCurrent(workflow);render()}
 }catch(e){await list;throw e}
 const result=await list;
 if(result.error)throw result.error;
 if(stillCurrent())putList(result.value);
}
async function prepare(nodes,offline=false){
 clearPrepared();const useHandoff=!offline&&$('use-handoff').checked;const useSkills=!offline&&$('use-skills').checked;const roleContext=!offline&&catalog?.role_context===true&&$('role-context').checked;const batch=[];for(const node of nodes){const selected=excerptSelections.get(current.workflow_id+':'+node.task_id);if(selected?.owner===owner)preparedSpans[node.task_id]=selected.spans;const r=await runtime('preview',{...(Object.keys(preparedSpans).length?{evidence_selections:preparedSpans}:{}),...(useHandoff?{use_handoff:true}:{}),...(useSkills?{use_skills:true}:{}),workflow_id:current.workflow_id,task_id:node.task_id,version:node.version,consent:true,...(roleContext?{role_context:true}:{})});batch.push({task_id:node.task_id,version:r.version,input_sha256:r.input_sha256,preview:r.preview,background:r.background})}
 offlinePreview=offline;preparedRoleContext=roleContext;preparedSkills=useSkills;preparedHandoff=useHandoff;prepared=batch;deskPreview(batch);$('preview').textContent=JSON.stringify(batch.map(x=>x.preview),null,2);$('preview-box').hidden=false;$('preview-box').open=true;setCurrent((await runtime('get',{workflow_id:current.workflow_id})).workflow);render();$('preview-box').querySelector('summary').focus();message('Đã chuẩn bị '+batch.length+' bước; chưa gọi công cụ hoặc model. Đọc dữ liệu rồi xác nhận.')
}
function template(){
 const value=$('template').value,query=$('query').value.trim(),params={};let role,tool=value;
 if(value==='render_research'){
  if(catalog?.render_arxiv!==true||!query||query.length>180||/[\u0000-\u001f\u007f]/.test(query))throw Error('Nhập từ khóa công khai dài 1 đến 180 ký tự.');
  return ['render_arxiv','crossref'].map(registry=>({id:registry,role:'sofia',kind:'tool',tool:'search',
    parameters:{query,approved_public_value:query,registry,limit:3}}));
 }
 if(value==='ncbi_evidence'){
  if(catalog?.ncbi_evidence!==true||!/^PMC[1-9][0-9]{0,9}$/.test(query))throw Error('Nhập đúng mã PMCID công khai, ví dụ PMC9992853.');
  return [{id:'evidence',role:'sofia',kind:'tool',tool:'evidence',parameters:{pmcid:query,
    approved_public_value:query,pmc_provider:'ncbi',approved_destination:'pmc.ncbi.nlm.nih.gov'}}];
 }
 const mapping={native_search:'sofia',statistics:'leo',citation:'oliver',search:'sofia',evidence:'sofia',knowledge:'atlas',review:'eva',publication:'iris'};
 if(value==='statistics'){
  const method=$('stat-method').value;
  if(method==='descriptive')params.include_variance=true;
  else params.method=method;
  if(method==='normal_z_power_one_sample'){
   const planned_sample_size=$('planned-n').valueAsNumber,standardized_effect=$('planned-effect').valueAsNumber,alpha=$('planned-alpha').valueAsNumber;
   if(!Number.isInteger(planned_sample_size)||planned_sample_size<2||planned_sample_size>100000||!Number.isFinite(standardized_effect)||Math.abs(standardized_effect)>10||!Number.isFinite(alpha)||alpha<.000001||alpha>.2)throw Error('Nhập đúng cỡ mẫu, chênh lệch chuẩn hóa và mức ý nghĩa.');
   Object.assign(params,{planned_sample_size,standardized_effect,alpha});
  }else if(['anova','chi_square','fisher_exact','kruskal_wallis','levene_median'].includes(method)){
   let groups;try{groups=JSON.parse($('stat-groups').value)}catch{throw Error('Nhập nhóm hoặc bảng tần số JSON hợp lệ.')}
   if(!Array.isArray(groups)||!groups.every(row=>Array.isArray(row)&&row.every(Number.isFinite)))throw Error('Nhập các nhóm số hữu hạn.');
   params.groups=groups;
  }else{
   params.values=numbers($('values').value);
   if(params.values.length<(['holm','benjamini_hochberg'].includes(method)?1:2))throw Error('Nhập đủ số liệu thật.');
   if(!['descriptive','holm','benjamini_hochberg'].includes(method)){
    params.paired_values=numbers($('stat-second').value);
    if(params.paired_values.length<2)throw Error('Nhập dãy số thứ hai.');
   }
  }
 }
 if(['native_search','search','evidence','knowledge','research'].includes(value))params.query=query;
 if(value==='knowledge'&&$('knowledge-source').value)params.source_ids=[$('knowledge-source').value];
 if(value==='citation')params.doi=query;
 if(['native_search','search','citation'].includes(value))params.approved_public_value=query;
 if(value==='publication')params.format=$('format').value;
 if(value==='research')return [{id:'evidence',role:'sofia',kind:'tool',tool:'evidence',parameters:params},{id:'write',role:'mia',kind:'model',instruction:$('goal').value,deps:['evidence']},{id:'review',role:'eva',kind:'tool',tool:'review',parameters:{},deps:['write']}];
 if(value==='model')return null;
 role=mapping[value];return [{id:tool,role,kind:'tool',tool,parameters:params}];
}
$('suggest').onclick=()=>locked(async()=>{clearPrepared();assistStatus('');if($('template').value===adviceTask){
 const r=await runtime('assisted_tool_advice_plan',{goal:$('goal').value,free:true});
 setPlan(r.nodes);$('store-consent').checked=false;$('decision-consent').checked=false;
 message('Đã tạo đề xuất tư vấn. Chưa gửi mục tiêu đến model; sau khi lưu cần xem và xác nhận riêng.');return;
 }if($('template').value==='assisted'){
 const publicFollowup=$('public-followup').value.trim();
 if(recoveryDraft&&publicFollowup)throw Error('Luồng khôi phục chỉ nhận một truy vấn mới. Bỏ trống vòng 2.');
 const r=await runtime('assisted_plan',{goal:$('goal').value,free:true,inputs:{public_value:$('query').value.trim(),public_followup:publicFollowup,project_query:$('project-query').value.trim(),values:numbers($('assist-values').value),write_draft:$('assist-draft').checked,export_draft:$('assist-export').checked}});
 setPlan(r.nodes);$('store-consent').checked=false;$('decision-consent').checked=false;
 message(r.missing.length?r.missing.map(x=>assistMessages[x]||'Công cụ hiện không khả dụng.').join(' '):'Đã đề xuất '+r.nodes.length+' bước; chưa chạy công cụ hay gọi AI.');return;
 }let nodes=template();if(!nodes){const engine=$('engine').value;if(engine!=='local'&&!$('decision-consent').checked)throw Error('Xác nhận gửi mục tiêu đến engine đã chọn trước.');const r=await runtime('plan',{goal:$('goal').value,engine,request_id:uuid(),free:engine!=='modal',clef_consent:$('decision-consent').checked,reasoning_consent:$('decision-consent').checked,modal_consent:$('decision-consent').checked});nodes=r.nodes;message(r.decision.intelligence?.needsReview?'Đề xuất còn điểm chưa chắc chắn; chỉnh các bước và xác nhận lưu trước khi thực thi.':'Đã đề xuất nhân sự; chưa thực thi.')}else message('Đã tạo đề xuất dùng thuật toán hoặc gateway hiện có; chưa thực thi.');setPlan(nodes);$('store-consent').checked=false;$('decision-consent').checked=false});
$('create').onclick=()=>locked(async()=>{clearPrepared();const nodes=JSON.parse($('plan').value);clearResult();clearRevision();const lineage=recoveryDraft&&recoveryDraft.project===project.id&&recoveryDraft.revision===project.revision&&recoveryDraft.goal===$('goal').value.trim()&&$('template').value==='assisted'&&nodes[0]?.tool==='native_search'?{recovery_from:recoveryDraft.id}:{};current=(await runtime('create',{workflow_id:uuid(),project_id:project.id,project_revision:project.revision,goal:$('goal').value,nodes,priority:Number($('priority').value),free:true,consent:true,...(catalog?.background_model_primary_only===true&&nodes.some(n=>n.kind==='model')&&$('background-primary').checked?{background_primary_only:true}:{}),...(['assisted',adviceTask].includes($('template').value)?{execution_mode:'assisted'}:{}),...lineage})).workflow;recoveryDraft=null;render();showPane('run',true);await loadList();message('Kế hoạch đã lưu. Chọn bước để xem dữ liệu; chưa gọi AI.');$('store-consent').checked=false;$('background-primary').checked=false;
 if($('template').value==='render_research'){
  const ready=readyNodes(current);
  if(ready.length===2&&ready.every(n=>n.tool==='search')&&
     ready.map(n=>n.input.parameters.registry).sort().join(',')==='crossref,render_arxiv'){
   await prepare(ready);
   message('Hai đích gửi đã hiển thị. Xác nhận một lần để chạy hai nguồn; chưa gửi truy vấn.');
  }
 }
});
$('list').onchange=()=>locked(async()=>{clearPrepared();clearResult();clearRevision();const workflow_id=$('list').value;if(!workflow_id){current=null;render();return}current=(await runtime('get',{workflow_id})).workflow;$('project').value=current.project_id;await chooseProject();render();message('Đã mở workflow đã lưu; không tự chạy lại bước cũ.')});
function clearRevision(){
 for(const key of ['reason','public','private','values'])$('revision-'+key).value='';
}
$('knowledge-source').onchange=()=>{clearPrepared();invalidateKnowledgeDraft(false);controls()};
$('revision-reason').oninput=controls;
$('append').onclick=()=>locked(async()=>{
 clearPrepared();const r=await runtime('assisted_append',{workflow_id:current.workflow_id,revision_id:uuid(),version:current.version,consent:true,free:true,reason:$('revision-reason').value.trim(),inputs:{public_value:$('revision-public').value.trim(),project_query:$('revision-private').value.trim(),values:numbers($('revision-values').value)}});
 clearRevision();await refreshCurrent();message('Đã lưu lần điều chỉnh '+r.receipt.version+'. Chưa chạy bước mới; checkpoint cũ giữ nguyên.');
});
$('assist-review').onclick=()=>locked(async()=>{
 const r=await runtime('assisted_observe',{workflow_id:current.workflow_id,free:true});assistStatus(assistMessages[r.next_action]||'Đã đọc checkpoint.');
 renderObservations(r.observations);renderToolAdvice(r.tool_suggestion);$('events').textContent=JSON.stringify(r.observations,null,2);$('observation-heading').focus();
});
$('batch').onclick=()=>locked(()=>prepare(readyNodes(current).slice(0,2)));
$('offline-batch').onclick=()=>locked(()=>prepare(offlineReady(current).slice(0,8),true));
$('run-offline').onclick=()=>locked(async()=>{
 if(!offlinePreview||!$('run-consent').checked)return;
 const approvals=prepared.map(({task_id,version,input_sha256})=>({task_id,version,input_sha256}));
 clearPrepared();channel?.postMessage({type:'execution-requested'});
 const r=await runtime('run_bounded',{workflow_id:current.workflow_id,approvals,consent:true,free:true});
 setCurrent(r.workflow);render();clearResult();$('result-heading').textContent='Kết quả các bước ngoại tuyến';$('result-summary').textContent='Chọn từng bước để đọc kết quả đã lưu.';showTechnicalResult(r.receipts);
 const reason={batch_complete:'Đã xử lý danh sách đã duyệt.',deadline_before_next_step:'Đã hết thời gian trước bước tiếp theo.',
 missing_evidence_needs_review:'Thiếu bằng chứng. Cần kiểm tra trước khi chạy tiếp.',step_held_no_replay:'Một bước cần xem checkpoint; không tự gọi lại.'};
 message(reason[r.reason]||'Đã đọc trạng thái.');
});
$('run-background').onclick=()=>locked(async()=>{
 const approval=prepared.length===1?prepared[0]:null;
 if($('run-background').hidden||!approval?.background||!$('run-consent').checked)return;
 const {task_id,version,input_sha256,background:{job_version}}=approval;
 const name=approval.preview.kind==='model'?'AI':'thống kê';
 try{
  await runtime('background_approve',{workflow_id:current.workflow_id,task_id,version,input_sha256,job_version,consent:true,free:true,...(preparedRoleContext?{role_context:true}:{})});
 }catch(e){
  if(e.status!==409||e.message!=='Background approval deadline reached')throw e;
  clearPrepared();
  message('Kế hoạch này đã hết hạn duyệt chạy nền. Tạo kế hoạch mới nếu muốn chạy nền. Kết quả đã lưu vẫn được giữ.');
  return;
 }
 clearPrepared();await refreshCurrent();channel?.postMessage({type:'changed'});
 message('Đã duyệt bước '+name+' chạy nền. Bạn có thể đóng tab. Xem hạn bắt đầu ở dòng của bước; nếu hết hạn mà chưa chạy, mở lại để xem và duyệt mới.');
});
$('use-handoff').onchange=clearPrepared;$('role-context').onchange=clearPrepared;$('use-skills').onchange=clearPrepared;
$('run').onclick=()=>locked(async()=>{
 const roleContext=preparedRoleContext,useSkills=preparedSkills,useHandoff=preparedHandoff,spans=preparedSpans;
 const approvals=prepared.map(({task_id,version,input_sha256})=>({task_id,version,input_sha256}));
 clearPrepared();channel?.postMessage({type:'execution-requested'});
 const r=await runtime('run_ready',{...(Object.keys(spans).length?{evidence_selections:spans}:{}),...(useHandoff?{use_handoff:true}:{}),...(useSkills?{use_skills:true}:{}),workflow_id:current.workflow_id,approvals,consent:true,free:true,...(roleContext?{role_context:true}:{})});
 setCurrent(r.workflow);render();
 const selected=current.nodes.filter(n=>approvals.some(x=>x.task_id===n.task_id));
 const held=(r.results||[]).filter(x=>x.status==='held');
 if(selected.length===1)showResult(selected[0]);
 else {clearResult();$('result-heading').textContent='Kết quả các bước đã chọn';$('result-summary').textContent='Chọn từng bước để đọc kết quả đã lưu.';showTechnicalResult(selected.map(n=>({task:n.task_id,state:n.state,result:n.result})));}
 if(held.length){
  $('result-summary').textContent='Bước chưa được gửi: dữ liệu, quyền hoặc phiên bản có thể đã đổi. Xem lại dữ liệu và duyệt mới.';
  showTechnicalResult({held:held.map(x=>({task_id:x.task_id,status:x.status,http_status:x.http_status,error:x.error})),checkpoints:selected.map(n=>({task_id:n.task_id,state:n.state,result:n.result}))});
  message('Đã giữ '+held.length+' bước trước thực thi. Mở Xem dữ liệu bước để đọc lý do và phê duyệt lại; không tự gửi lại.');
 }else message('Đã đọc trạng thái đã ghi nhận. Nếu một bước bị giữ, xem lỗi và checkpoint; không tự gửi lại.');
});
for(const command of ['pause','resume','cancel'])$(command).onclick=async()=>{if(controlBusy||!current)return;controlBusy=true;const workflow_id=current.workflow_id,version=current.version;clearPrepared();controls();try{await runtime('control',{workflow_id,version,command,consent:true});setCurrent((await runtime('get',{workflow_id})).workflow);render();channel?.postMessage({type:'changed'});message('Đã '+({pause:'tạm dừng',resume:'mở lại các bước chưa gửi',cancel:'dừng workflow'}[command])+'. Bước đã gửi không được tự phát lại.')}catch(e){message(e.message)}finally{controlBusy=false;controls()}};
$('project').onchange=()=>{ $('background-primary').checked=false;return locked(chooseProject)};$('run-consent').onchange=controls;$('store-consent').onchange=controls;$('memory-consent').onchange=controls;
for(const name of ['goal','plan','template','query','values','stat-method','stat-second','stat-groups','planned-n','planned-effect','planned-alpha','format','engine','public-followup','project-query','assist-values','assist-draft','assist-export'])$(name).addEventListener('input',()=>{if(name==='plan')planValid=renderPlan();clearPrepared();$('background-primary').checked=false;$('store-consent').checked=false;$('decision-consent').checked=false;controls()});
$('memory-list').onchange=()=>{memory=memories.find(m=>m.memory_id===$('memory-list').value)||null;$('memory-title').value=memory?.title||'';$('memory-content').value=memory?.content||'';$('memory-scope').value=memory?.scope||'project';$('memory-agent').value=memory?.agent_id||'';$('memory-id').textContent=memory?'memory_ids: ["'+memory.memory_id+'"] · v'+memory.version:'';$('memory-consent').checked=false;clearPrepared();controls()};
$('memory-save').onclick=()=>locked(async()=>{clearPrepared();await runtime('memory_put',{project_id:project.id,memory_id:memory?.memory_id||uuid(),version:memory?.version||0,scope:$('memory-scope').value,agent_id:$('memory-agent').value||null,title:$('memory-title').value,content:$('memory-content').value,ttl:7*86400,consent:true});memory=null;$('memory-consent').checked=false;await loadMemory();message('Đã lưu ghi nhớ theo dự án. Chưa gửi đến model.')});
$('memory-delete').onclick=()=>locked(async()=>{clearPrepared();await runtime('memory_delete',{project_id:project.id,memory_id:memory.memory_id,version:memory.version,consent:true});memory=null;$('memory-consent').checked=false;await loadMemory();message('Đã xóa ghi nhớ đang chọn; các bản nháp và workflow cũ được giữ nguyên.')});
function saveFile(file,data=file.content){
 const url=URL.createObjectURL(new Blob([data],{type:file.mime||'text/markdown;charset=utf-8'})),a=document.createElement('a');
 a.href=url;a.download=file.filename||'draft.md';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
}
$('download').onclick=()=>locked(async()=>{
 const selected=download;if(!selected)return;
 const bytes=await verifiedPublicationBytes(selected.file);
 if(download!==selected||!selected.valid())throw Error('Kết quả tải đã thay đổi. Hãy mở lại checkpoint.');
 saveFile(selected.file,bytes);
});
function applyEntry(linked){
 const incoming=entry;entry=null;
 if(linked||!incoming||incoming.owner!==owner||$('goal').value)return;
 $('goal').value=incoming.goal;
 $('template').value=catalog.assisted?'assisted':'research';
 $('entry-note').hidden=false;
}
async function start(){
 $('workspace').hidden=true;
 const params=new URL(location.href).searchParams,linked=params.get('workflow');
 if(linked)showPane('run');
 message('Đang kiểm tra phiên và cấu hình…');
 const s=await api('status');owner=s.user?.id||null;
 if(!owner){entry=null;$('login').href=workflowCloudLoginHref(linked);$('login').hidden=false;$('workspace').hidden=true;message('Đăng nhập Google để sử dụng workflow riêng của bạn.');controls();return}
 catalog=await runtime('catalog');
 const assisted=$('template').querySelector('option[value=assisted]');
 assisted.disabled=assisted.hidden=!catalog.assisted;
 const adviceOption=$('template').querySelector('option[value='+adviceTask+']');
 adviceOption.disabled=adviceOption.hidden=!catalog.tool_advice;
 $('offline-batch').hidden=!catalog.assisted;$('assist-review').hidden=!catalog.assisted;
 const ncbi=$('template').querySelector('option[value=ncbi_evidence]');
 ncbi.disabled=ncbi.hidden=catalog.ncbi_evidence!==true;
 const renderResearch=$('template').querySelector('option[value=render_research]');
 renderResearch.disabled=renderResearch.hidden=catalog.render_arxiv!==true;
 const native=catalog.tools?.find(t=>t.tool_id==='native_search');
 $('template').querySelector('option[value=native_search]').disabled=!native?.available;
 if(!native?.available&&$('template').value==='native_search')$('template').value='statistics';
 if(!catalog.enabled){entry=null;message('Unified Harness chưa bật trên máy chủ này.');controls();return}
 // These same-owner reads share no state or dependencies. Keep session
 // verification, capability check and all execution approvals serial.
 const session=owner;
 const [decision,projectList,workflowList,deepLink]=await Promise.all([
  api('ai_account_decision_status'),api('list'),runtime('list'),
  linked?runtime('get',{workflow_id:linked}):null
 ]);
 if(owner!==session)return;
 decisionStatus=decision;
 $('free-runtime-rows').replaceChildren(...freeRuntimeRows(catalog,decisionStatus).map(({label,state,detail})=>{
  const row=deskElement('li');
  row.append(deskElement('strong','',label),deskElement('span','',state),deskElement('p','',detail));
  return row;
 }));
 for(const option of $('engine').options){
  if(option.value==='modal'){
   const maintenance=decisionStatus.modalStatus==='maintenance';
   option.disabled=maintenance||!decisionStatus.modalEnabled;
   option.textContent=maintenance?'Modal Jeeves · Đang bảo trì':'Modal Jeeves · Cần quyền GPU';
  }else option.disabled=option.value==='clef'?!decisionStatus.clefEnabled:option.value==='reasoning'?!decisionStatus.reasoningConfigured:false;
 }
 $('login').hidden=true;$('catalog').replaceChildren();
 $('memory-agent').replaceChildren(new Option('Mọi nhân sự trong dự án',''));
 for(const r of catalog.roles){const p=document.createElement('p');p.textContent=r.agent_id+' · '+r.tools.join(', ');$('catalog').append(p);$('memory-agent').add(new Option(r.agent_id,r.agent_id))}
 if(deepLink)current=deepLink.workflow;
 putProjects(projectList,deepLink?.workflow.project_id||$('project').value||params.get('project'));
 putList(workflowList);
 await chooseProject();
 applyEntry(linked);
 if(deepLink)render();
 $('workspace').hidden=false;
 message('Đã đăng nhập · Các bước AI dùng Free Only.');controls();
}
$('refresh').onclick=()=>locked(async()=>{if(!owner||$('workspace').hidden)await start();else await refreshCurrent()});
document.addEventListener('visibilitychange',()=>{clearPrepared();schedulePoll(!document.hidden)});
window.addEventListener('pagehide',event=>{
 // A frozen history entry must not show a cached authenticated workspace
 // or keep an approval. Retain only its already-open workflow pointer.
 const id=current?.workflow_id;
 historyWorkflow=event.persisted&&owner&&typeof id==='string'
  &&/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(id)?id:null;
 $('workspace').hidden=true;$('login').hidden=true;
 message('Đang kiểm tra phiên…');
 clearTimeout(clock);clock=null;channel?.close();entry=null;owner=null;current=null;
 clearPrepared();
});
window.addEventListener('pageshow',event=>{
 if(!event.persisted)return;
 // A fresh document restores the owner check, the read-only checkpoint
 // and the polling channel; nothing from the old consent is replayed.
 const target=new URL(location.href);
 if(historyWorkflow)target.searchParams.set('workflow',historyWorkflow);
 historyWorkflow=null;
 if(target.href===location.href)location.reload();
 else location.replace(target.href);
});
busy=true;controls();start().catch(e=>message(e.message)).finally(()=>{busy=false;controls()});
