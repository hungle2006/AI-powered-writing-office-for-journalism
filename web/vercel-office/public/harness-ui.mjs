import {checkDraftCitations,renderDraftCitations} from './harness-citation-review.mjs?v=1';
import {stateLabel,readyNodes} from './harness-state.mjs?v=1';
const $=id=>document.getElementById('hr-'+id),uuid=()=>crypto.randomUUID();
const offlineTools=new Set(['statistics','evidence','knowledge','review']);
const offlineReady=w=>readyNodes(w).filter(n=>offlineTools.has(n.tool)&&n.attempts===0&&!n.input.deps.length);
let offlinePreview=false;
let owner=null,projects=[],project=null,current=null,prepared=[],busy=false,memories=[],memory=null,download=null,clock=null,catalog=null,decisionStatus=null,controlBusy=false;
const channel=typeof BroadcastChannel==='function'?new BroadcastChannel('office-harness'):null;
const message=x=>$('status').textContent=x;
const assistMessages={
 manual_goal_review:'Cần rà soát mục tiêu thủ công.',
 numeric_sample_required:'Nhập ít nhất hai số liệu thật.',
 explicit_research_goal_required:'Nêu rõ mục tiêu tìm tài liệu hoặc kiểm chứng.',
 shorter_public_query_required:'Truy vấn công khai tối đa 180 ký tự.',
 explicit_search_input_required:'Nhập riêng truy vấn công khai hoặc truy vấn nội bộ.',
 structured_input_or_manual_plan_required:'Bổ sung dữ liệu có cấu trúc hoặc chọn luồng thủ công.',
 source_excerpts_required_for_draft:'Chỉ đề xuất soạn nháp từ trích đoạn, không từ metadata.',
 pause:'Dừng ở checkpoint; không tự chạy lại.',
 evaluate_result:'Đang chờ kết quả của bước đã gửi.',
 propose_plan_update:'Thiếu nguồn phù hợp. Hãy sửa truy vấn và tạo kế hoạch mới; lịch sử cũ sẽ được giữ.',
 finish:'Đã ghi nhận kết quả. Không đồng nghĩa đã xác minh nội dung.',
 request_approval:'Bước tiếp theo vẫn cần xem và xác nhận dữ liệu.'
};
function numbers(value){const items=value.split(/[,;\n]/).map(x=>x.trim()).filter(Boolean);if(items.some(x=>!/^[-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?$/i.test(x)||!Number.isFinite(Number(x))))throw Error('Chỉ nhập số hữu hạn, dùng dấu chấm cho phần thập phân.');return items.map(Number)}
function assistStatus(value){$('assist-note').textContent=value;$('assist-note').hidden=!value}

async function api(action,data={}){
 const r=await fetch('/api/cloud',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,expected_owner:owner,...data})});
 let value;try{value=await r.json()}catch{throw Error('Phản hồi chưa xác minh; đọc lại workflow, không tự chạy lại.')}
 if(!r.ok){if(r.status===401){owner=null;$('workspace').hidden=true;$('login').hidden=false}throw Error(value.error||'HTTP '+r.status)}return value;
}
const runtime=(action,data={})=>api('ai_account_harness_'+action,data);
function clearPrepared(){offlinePreview=false;prepared=[];$('preview-box').hidden=true;$('preview').textContent='';$('run-consent').checked=false;controls()}
function controls(){
 const enabled=!!owner&&!busy&&!!catalog?.enabled,canControl=!!owner&&!!catalog?.enabled&&!controlBusy;
 $('offline-batch').disabled=!enabled||current?.control!=='queued'||current.execution_policy?.expired||!offlineReady(current).length;
 $('run-offline').hidden=!offlinePreview;
 $('run-offline').disabled=!enabled||!offlinePreview||!prepared.length||!$('run-consent').checked;
 $('run').hidden=offlinePreview;
 $('assist-review').disabled=!enabled||!current;
 $('revision-box').hidden=!catalog?.assisted||!current;
 $('append').disabled=!enabled||current?.control!=='queued'||current.execution_policy?.expired||!$('revision-reason').value.trim()||current.revisions?.length>=3;
 $('assist-inputs').hidden=!catalog?.assisted||$('template').value!=='assisted';
 $('project').disabled=busy||controlBusy;$('list').disabled=busy||controlBusy;
 for(const name of ['create','suggest','memory-save','refresh'])$(name).disabled=!enabled;
 $('create').disabled=!enabled||!project||!$('store-consent').checked||!$('goal').value.trim();
 $('run-consent').disabled=!enabled||!prepared.length;$('run').disabled=!enabled||!prepared.length||!$('run-consent').checked;
 $('pause').disabled=!canControl||!current||current.control!=='queued'||current.state==='completed';$('resume').disabled=!canControl||current?.control!=='paused';$('cancel').disabled=!canControl||!current||['completed','cancelled'].includes(current.state);
 $('batch').disabled=!enabled||current?.control!=='queued'||current.execution_policy?.expired||!readyNodes(current).length;
 $('memory-delete').disabled=!enabled||!memory||!$('memory-consent').checked;$('memory-save').disabled=!enabled||!project||!$('memory-consent').checked;
 for(const row of $('nodes').children)for(const b of row.querySelectorAll('button'))b.disabled=!enabled||(b.dataset.ready==='false');
}
async function locked(fn){if(busy)return;busy=true;controls();const notice=setTimeout(()=>message('Vẫn đang chờ kết quả; yêu cầu không bị hủy và không tự gửi lại.'),12000);try{await fn();channel?.postMessage({type:'changed'})}catch(e){message(e.message)}finally{clearTimeout(notice);busy=false;controls()}}
async function loadProjects(){const r=await api('list');projects=r.projects||[];const chosen=$('project').value||new URL(location.href).searchParams.get('project')||'';$('project').replaceChildren(new Option('Chọn dự án',''));for(const p of projects)$('project').add(new Option(p.topic+' · r'+p.revision,p.id));$('project').value=chosen;await chooseProject()}
async function chooseProject(){clearPrepared();if(current&&current.project_id!==$('project').value){current=null;clearResult();$('progress').textContent='Chưa mở workflow.';render()}project=null;memory=null;memories=[];$('memory-list').replaceChildren(new Option('Ghi nhớ mới',''));const id=$('project').value;if(!id){$('project-note').textContent='Tạo và lưu dự án trong Cloud trước khi lập kế hoạch.';return}project=(await api('get',{id})).project;$('project-note').textContent='Phiên bản '+project.revision+' · '+(project.sources?.length||0)+' nguồn đã lưu. Khi dữ liệu đổi, cần lập workflow mới.';await loadMemory();controls()}
async function loadMemory(){if(!project)return;memories=(await runtime('memory_list',{project_id:project.id})).memories;$('memory-list').replaceChildren(new Option('Ghi nhớ mới',''));for(const m of memories)$('memory-list').add(new Option(m.title+' · '+m.scope,m.memory_id))}
async function loadList(){const r=await runtime('list');const chosen=current?.workflow_id||$('list').value;$('list').replaceChildren(new Option('Chọn workflow',''));for(const w of r.workflows)$('list').add(new Option(w.goal.slice(0,80)+' · '+w.control+' · P'+w.priority,w.workflow_id));$('list').value=chosen||''}
function clearResult(){ assistStatus(''); $('citation-review').hidden=true; $('citation-review-content').replaceChildren(); $('result').textContent='Chọn một bước để xem checkpoint.'; $('task-link').hidden=true; download=null; $('download').hidden=true; }
function showResult(node){clearResult();const r=node.result;if(node.kind==='model'&&r?.text){renderDraftCitations($('citation-review-content'),checkDraftCitations(r.text,node,current,project));$('citation-review').hidden=false;}$('result').textContent=r?.text||JSON.stringify(r||{state:node.state,error_code:node.error_code},null,2);$('events').textContent=JSON.stringify(node.events,null,2);$('task-link').hidden=node.kind!=='model'||!r?.text;download=r?.scientific?.operation==='publication'?r.scientific:null;$('download').hidden=!download}
function setCurrent(w){if(!current||current.workflow_id!==w.workflow_id||w.version>=current.version)current=w}
function render(){
 const revisions=$('revisions');revisions.replaceChildren();for(const r of current?.revisions||[]){const li=document.createElement('li');li.textContent='Lần '+r.version+' · '+r.reason+' · '+r.task_id;revisions.append(li)}
 const list=$('nodes');list.replaceChildren();if(!current){controls();return}
 $('progress').textContent=current.goal+' · '+stateLabel(current.state)+' · '+current.progress.completed+'/'+current.progress.total+' bước đã hoàn tất kết quả · r'+current.project_revision+(current.execution_policy?.expired?' · Hết hạn bắt đầu bước mới':current.execution_policy?' · Tối đa 8 bước, 3 lần gọi model, không tự gửi lại':'');
 $('events').textContent=JSON.stringify(current.events,null,2);const ready=new Set((current.execution_policy?.expired?[]:readyNodes(current)).map(n=>n.task_id));
 for(const n of current.nodes){const li=document.createElement('li'),head=document.createElement('strong'),note=document.createElement('small'),view=document.createElement('button'),preview=document.createElement('button');head.textContent=n.input.id+' · '+n.role+' · '+stateLabel(n.state);note.textContent=(n.tool||n.input.route?.primary?.provider+' / '+n.input.route?.primary?.model)+' · '+(n.input.deps.length?'Sau '+n.input.deps.join(', '):'Không có phụ thuộc')+(n.error_code?' · '+n.error_code:'');view.textContent='Xem checkpoint';view.onclick=()=>showResult(n);preview.textContent='Xem dữ liệu bước';preview.dataset.ready=String(ready.has(n.task_id)&&current.control==='queued');preview.onclick=()=>locked(()=>prepare([n]));li.append(head,note,view,preview);if(!current.execution_policy&&n.kind==='tool'&&['statistics','knowledge','evidence','review','publication'].includes(n.tool)&&['failed','retryable_error'].includes(n.state)&&n.result&&n.attempts<3){const retry=document.createElement('button');retry.textContent='Chuẩn bị chạy lại công cụ ngoại tuyến';retry.onclick=()=>locked(async()=>{clearPrepared();await runtime('retry',{workflow_id:current.workflow_id,task_id:n.task_id,version:n.version,consent:true});await refreshCurrent();message('Đã đặt lại công cụ ngoại tuyến; xem và xác nhận dữ liệu để chạy lại. Tối đa 3 lần.');});li.append(retry)}list.append(li)}
 if(clock)clearTimeout(clock);clock=null;if(!document.hidden&&current.nodes.some(n=>['planning','retrieving','researching','reading','analyzing','computing','writing','reviewing'].includes(n.state)))clock=setTimeout(()=>locked(refreshCurrent),30000);controls();
}
async function refreshCurrent(){if(current){setCurrent((await runtime('get',{workflow_id:current.workflow_id})).workflow);render()}await loadList()}
async function prepare(nodes,offline=false){
 clearPrepared();const batch=[];for(const node of nodes){const r=await runtime('preview',{workflow_id:current.workflow_id,task_id:node.task_id,version:node.version,consent:true});batch.push({task_id:node.task_id,version:r.version,input_sha256:r.input_sha256,preview:r.preview})}
 offlinePreview=offline;prepared=batch;$('preview').textContent=JSON.stringify(batch.map(x=>x.preview),null,2);$('preview-box').hidden=false;$('preview-box').open=true;setCurrent((await runtime('get',{workflow_id:current.workflow_id})).workflow);render();message('Đã chuẩn bị '+batch.length+' bước; chưa gọi công cụ hoặc model. Đọc dữ liệu rồi xác nhận.')
}
function template(){
 const value=$('template').value,query=$('query').value.trim(),params={};let role,tool=value;
 const mapping={native_search:'sofia',statistics:'leo',citation:'oliver',search:'sofia',evidence:'sofia',knowledge:'atlas',review:'eva',publication:'iris'};
 if(value==='statistics'){params.values=$('values').value.split(/[,;\n]/).filter(x=>x.trim()).map(x=>Number(x.trim()));if(!params.values.length||!params.values.every(Number.isFinite))throw Error('Nhập số liệu hữu hạn, phân cách bằng dấu phẩy.');}
 if(['native_search','search','evidence','knowledge','research'].includes(value))params.query=query;
 if(value==='citation')params.doi=query;
 if(['native_search','search','citation'].includes(value))params.approved_public_value=query;
 if(value==='publication')params.format=$('format').value;
 if(value==='research')return [{id:'evidence',role:'sofia',kind:'tool',tool:'evidence',parameters:params},{id:'write',role:'mia',kind:'model',instruction:$('goal').value,deps:['evidence']},{id:'review',role:'eva',kind:'tool',tool:'review',parameters:{},deps:['write']}];
 if(value==='model')return null;
 role=mapping[value];return [{id:tool,role,kind:'tool',tool,parameters:params}];
}
$('suggest').onclick=()=>locked(async()=>{clearPrepared();assistStatus('');if($('template').value==='assisted'){
 const r=await runtime('assisted_plan',{goal:$('goal').value,free:true,inputs:{public_value:$('query').value.trim(),project_query:$('project-query').value.trim(),values:numbers($('assist-values').value),write_draft:$('assist-draft').checked}});
 $('plan').value=JSON.stringify(r.nodes,null,2);$('store-consent').checked=false;$('decision-consent').checked=false;
 message(r.missing.length?r.missing.map(x=>assistMessages[x]||'Công cụ hiện không khả dụng.').join(' '):'Đã đề xuất '+r.nodes.length+' bước; chưa chạy công cụ hay gọi AI.');return;
 }let nodes=template();if(!nodes){const engine=$('engine').value;if(engine!=='local'&&!$('decision-consent').checked)throw Error('Xác nhận gửi mục tiêu đến engine đã chọn trước.');const r=await runtime('plan',{goal:$('goal').value,engine,request_id:uuid(),free:engine!=='modal',clef_consent:$('decision-consent').checked,reasoning_consent:$('decision-consent').checked,modal_consent:$('decision-consent').checked});nodes=r.nodes;message(r.decision.intelligence?.needsReview?'Đề xuất còn điểm chưa chắc chắn; chỉnh các bước và xác nhận lưu trước khi thực thi.':'Đã đề xuất nhân sự; chưa thực thi.')}else message('Đã tạo đề xuất dùng thuật toán hoặc gateway hiện có; chưa thực thi.');$('plan').value=JSON.stringify(nodes,null,2);$('store-consent').checked=false;$('decision-consent').checked=false});
$('create').onclick=()=>locked(async()=>{clearPrepared();const nodes=JSON.parse($('plan').value);clearResult();current=(await runtime('create',{workflow_id:uuid(),project_id:project.id,project_revision:project.revision,goal:$('goal').value,nodes,priority:Number($('priority').value),free:true,consent:true,...($('template').value==='assisted'?{execution_mode:'assisted'}:{})})).workflow;render();await loadList();message('Kế hoạch đã lưu. Chọn bước để xem dữ liệu; chưa gọi AI.');$('store-consent').checked=false});
$('list').onchange=()=>locked(async()=>{clearPrepared();clearResult();const workflow_id=$('list').value;if(!workflow_id){current=null;render();return}current=(await runtime('get',{workflow_id})).workflow;$('project').value=current.project_id;await chooseProject();render();message('Đã mở workflow đã lưu; không tự chạy lại bước cũ.')});
$('revision-reason').oninput=controls;
$('append').onclick=()=>locked(async()=>{
 clearPrepared();const r=await runtime('assisted_append',{workflow_id:current.workflow_id,revision_id:uuid(),version:current.version,consent:true,free:true,reason:$('revision-reason').value.trim(),inputs:{public_value:$('query').value.trim(),project_query:$('project-query').value.trim(),values:numbers($('assist-values').value)}});
 $('revision-reason').value='';await refreshCurrent();message('Đã lưu lần điều chỉnh '+r.receipt.version+'. Chưa chạy bước mới; checkpoint cũ giữ nguyên.');
});
$('assist-review').onclick=()=>locked(async()=>{
 const r=await runtime('assisted_observe',{workflow_id:current.workflow_id,free:true});assistStatus(assistMessages[r.next_action]||'Đã đọc checkpoint.');
 $('events').textContent=JSON.stringify(r.observations,null,2);$('events').closest('details').open=true;
});
$('batch').onclick=()=>locked(()=>prepare(readyNodes(current).slice(0,2)));
$('offline-batch').onclick=()=>locked(()=>prepare(offlineReady(current).slice(0,8),true));
$('run-offline').onclick=()=>locked(async()=>{
 if(!offlinePreview||!$('run-consent').checked)return;
 const approvals=prepared.map(({task_id,version,input_sha256})=>({task_id,version,input_sha256}));
 clearPrepared();channel?.postMessage({type:'execution-requested'});
 const r=await runtime('run_bounded',{workflow_id:current.workflow_id,approvals,consent:true,free:true});
 setCurrent(r.workflow);render();clearResult();$('result').textContent=JSON.stringify(r.receipts,null,2);
 const reason={batch_complete:'Đã xử lý danh sách đã duyệt.',deadline_before_next_step:'Đã hết thời gian trước bước tiếp theo.',
 missing_evidence_needs_review:'Thiếu bằng chứng. Cần kiểm tra trước khi chạy tiếp.',step_held_no_replay:'Một bước cần xem checkpoint; không tự gọi lại.'};
 message(reason[r.reason]||'Đã đọc trạng thái.');
});
$('run').onclick=()=>locked(async()=>{const approvals=prepared.map(({task_id,version,input_sha256})=>({task_id,version,input_sha256}));clearPrepared();channel?.postMessage({type:'execution-requested'});const r=await runtime('run_ready',{workflow_id:current.workflow_id,approvals,consent:true,free:true});setCurrent(r.workflow);render();const completed=current.nodes.filter(n=>approvals.some(x=>x.task_id===n.task_id));if(completed.length===1)showResult(completed[0]);else {clearResult();$('result').textContent=JSON.stringify(completed.map(n=>({task:n.task_id,state:n.state,result:n.result})),null,2);}message('Đã đọc trạng thái đã ghi nhận. Nếu một bước bị giữ, xem lỗi và checkpoint; không tự gửi lại.')});
for(const command of ['pause','resume','cancel'])$(command).onclick=async()=>{if(controlBusy||!current)return;controlBusy=true;const workflow_id=current.workflow_id,version=current.version;clearPrepared();controls();try{await runtime('control',{workflow_id,version,command,consent:true});setCurrent((await runtime('get',{workflow_id})).workflow);render();channel?.postMessage({type:'changed'});message('Đã '+({pause:'tạm dừng',resume:'mở lại các bước chưa gửi',cancel:'dừng workflow'}[command])+'. Bước đã gửi không được tự phát lại.')}catch(e){message(e.message)}finally{controlBusy=false;controls()}};
$('project').onchange=()=>locked(chooseProject);$('run-consent').onchange=controls;$('store-consent').onchange=controls;$('memory-consent').onchange=controls;
for(const name of ['goal','plan','template','query','values','format','engine','project-query','assist-values','assist-draft'])$(name).addEventListener('input',()=>{clearPrepared();$('store-consent').checked=false;$('decision-consent').checked=false;controls()});
$('memory-list').onchange=()=>{memory=memories.find(m=>m.memory_id===$('memory-list').value)||null;$('memory-title').value=memory?.title||'';$('memory-content').value=memory?.content||'';$('memory-scope').value=memory?.scope||'project';$('memory-agent').value=memory?.agent_id||'';$('memory-id').textContent=memory?'memory_ids: ["'+memory.memory_id+'"] · v'+memory.version:'';$('memory-consent').checked=false;clearPrepared();controls()};
$('memory-save').onclick=()=>locked(async()=>{clearPrepared();await runtime('memory_put',{project_id:project.id,memory_id:memory?.memory_id||uuid(),version:memory?.version||0,scope:$('memory-scope').value,agent_id:$('memory-agent').value||null,title:$('memory-title').value,content:$('memory-content').value,ttl:7*86400,consent:true});memory=null;$('memory-consent').checked=false;await loadMemory();message('Đã lưu ghi nhớ theo dự án. Chưa gửi đến model.')});
$('memory-delete').onclick=()=>locked(async()=>{clearPrepared();await runtime('memory_delete',{project_id:project.id,memory_id:memory.memory_id,version:memory.version,consent:true});memory=null;$('memory-consent').checked=false;await loadMemory();message('Đã xóa ghi nhớ đang chọn; các bản nháp và workflow cũ được giữ nguyên.')});
$('download').onclick=()=>{if(!download)return;const data=download.content_base64?Uint8Array.from(atob(download.content_base64),c=>c.charCodeAt(0)):download.content;const url=URL.createObjectURL(new Blob([data],{type:download.mime||'text/markdown;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download=download.filename||'draft.md';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
async function start(){message('Đang kiểm tra phiên và cấu hình…');const s=await api('status');owner=s.user?.id||null;if(!owner){$('login').hidden=false;$('workspace').hidden=true;message('Đăng nhập Google để sử dụng workflow riêng của bạn.');controls();return}catalog=await runtime('catalog');const assisted=$('template').querySelector('option[value=assisted]');assisted.disabled=assisted.hidden=!catalog.assisted;$('offline-batch').hidden=!catalog.assisted;$('assist-review').hidden=!catalog.assisted;const native=catalog.tools?.find(t=>t.tool_id==='native_search');$('template').querySelector('option[value=native_search]').disabled=!native?.available;if(!native?.available&&$('template').value==='native_search')$('template').value='statistics';if(!catalog.enabled){message('Unified Harness chưa bật trên máy chủ này.');controls();return}decisionStatus=await api('ai_account_decision_status');for(const option of $('engine').options)option.disabled=option.value==='modal'?!decisionStatus.modalEnabled:option.value==='clef'?!decisionStatus.clefEnabled:option.value==='reasoning'?!decisionStatus.reasoningConfigured:false;$('workspace').hidden=false;$('login').hidden=true;$('catalog').replaceChildren();$('memory-agent').replaceChildren(new Option('Mọi nhân sự trong dự án',''));for(const r of catalog.roles){const p=document.createElement('p');p.textContent=r.agent_id+' · '+r.tools.join(', ');$('catalog').append(p);$('memory-agent').add(new Option(r.agent_id,r.agent_id))}await loadProjects();await loadList();const linked=new URL(location.href).searchParams.get('workflow');if(linked){current=(await runtime('get',{workflow_id:linked})).workflow;$('list').value=linked;$('project').value=current.project_id;await chooseProject();render()}message('Đã xác thực · D1 workflow · Free Only cho các bước AI. Công cụ khoa học không dùng token AI.');controls()}
$('refresh').onclick=()=>locked(async()=>{if(!owner)await start();else await refreshCurrent()});
document.addEventListener('visibilitychange',()=>{if(document.hidden&&clock){clearTimeout(clock);clock=null}clearPrepared()});window.addEventListener('pagehide',()=>{clearTimeout(clock);channel?.close();owner=null;current=null;prepared=[]});
start().catch(e=>message(e.message));
