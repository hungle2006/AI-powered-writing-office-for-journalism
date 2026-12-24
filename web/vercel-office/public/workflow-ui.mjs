// Explicit, tab-driven orchestration. No stored credentials, no auto-resume or replay.
import {taskWaitNotice} from './ai-task-shared.mjs?v=4';
const $=id=>document.getElementById(id);
const roles=[['atlas','Atlas','Điều phối'],['sofia','Sofia','Nghiên cứu'],['leo','Leo','Dữ liệu'],['noah','Noah','Phân tích'],['oliver','Oliver','Trích dẫn'],['kai','Kai','Xác minh nguồn'],['mia','Mia','Viết nội dung'],['eva','Eva','Kiểm chứng'],['emma','Emma','Biên tập'],['luna','Luna','Định dạng'],['hugo','Hugo','Kiểm định'],['iris','Iris','Bàn giao']];
const core=['atlas','sofia','mia','eva','emma'];
const selected=new Set(core),checks=new Map();
const legacyProviders=['Groq','Google Gemini','OpenRouter Free'];
let semanticEnabled=false,losslessAvailable=false;
let taskProviders=new Set(),testProviders=new Set(),clefEnabled=false,clefApprovalExpired=false,modalEnabled=false,modalPending=false,modalConfigured=false,modalStatus='not_configured',localEnabled=false,decisionStoreEnabled=false,decisionSingle=null,reasoningConfigured=false,decisionNeedsReview=false,decisionRequest=null,pendingDecision=null,sessionEpoch=0;
let scientificProjects=new Map();
let owner=null,enabled=false,busy=false,running=false,prepared=null,rows=new Map(),current=null,createdId=null,createSignature=null;
const status=s=>$('workflow-status').textContent=s;
const clearPreview=()=>{prepared=null;$('workflow-run-consent').checked=false;$('workflow-input').hidden=true;$('workflow-input').textContent=''};
const clearConsent=()=>{clearPreview();$('workflow-consent').checked=false;$('workflow-run-consent').checked=false};
async function api(action,data={}){
 const controller=['ai_account_workflow_step','ai_account_decision','ai_account_decision_poll'].includes(action)?null:new AbortController();
 const timeout=controller?setTimeout(()=>controller.abort(),12000):null;
 try{
  const r=await fetch('./api/cloud',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,...data}),signal:controller?.signal});
  const j=await r.json();if(!r.ok)throw Error(j.error||'Không thể kết nối bộ điều phối');return j;
 }catch(e){if(e.name==='AbortError')throw Error('Hết thời gian chờ phản hồi');throw e}
 finally{if(timeout!==null)clearTimeout(timeout)}
}
function routeLabel(s){return s.provider+' / '+String(s.model).replace(/^[a-f0-9]{32}\//i,'')}
function readySlot(s){return s?.has_key===true&&s.task_allowed!==false&&Number.isSafeInteger(s.approved_until)&&s.approved_until>Date.now()/1000&&taskProviders.has(s.provider)}
function slotIssue(s){if(s?.has_key===true&&!taskProviders.has(s.provider))return s.provider+(testProviders.has(s.provider)?' · chỉ kiểm tra mẫu':' · chưa bật nhiệm vụ');if(s?.task_allowed===false)return s.provider+' · model chưa được bật cho nhiệm vụ thật';return 'Chưa có kết nối được duyệt hoặc đã hết hạn'}
function available(role){const r=rows.get(role);return Number.isSafeInteger(r?.revision)&&r.revision>0&&readySlot(r.primary)&&(!r.auto||readySlot(r.fallback))}
function nextStage(){return current?.stages.find(s=>s.status!=='completed'||!s.has_draft||['rejected','revision_requested'].includes(s.decision))}
function controls(){
 const locked=busy||running;for(const id of ['workflow-science-load','workflow-science-project','workflow-science-operation','workflow-science-query','workflow-science-record'])$(id).disabled=locked||!owner;$('decision-apply').disabled=locked||!pendingDecision||!$('decision-review').checked;
 $('decision-save').disabled=!owner||locked||!decisionStoreEnabled;$('decision-history').disabled=!owner||locked||!decisionStoreEnabled;$('decision-history-list').disabled=!owner||locked||!decisionStoreEnabled;
 $('decision-single').disabled=!owner||locked||!decisionSingle||!!pendingDecision||(decisionNeedsReview&&!$('decision-review').checked);
 const canSuggest=!!owner&&!locked&&!document.hidden&&!!$('workflow-goal').value.trim();
 const canUsePaid=canSuggest&&enabled;$('decision-auto').disabled=!canSuggest||!localEnabled;
 $('decision-reasoning-consent').disabled=!canSuggest||!reasoningConfigured;$('decision-reasoning').disabled=!canSuggest||!reasoningConfigured||!$('decision-reasoning-consent').checked;
 $('decision-clef-consent').disabled=!canSuggest||!clefEnabled||!semanticEnabled;$('decision-clef').disabled=!canSuggest||!clefEnabled||!semanticEnabled||!$('decision-clef-consent').checked;
 $('decision-modal-consent').disabled=!canUsePaid||!modalEnabled||!semanticEnabled||modalPending;$('decision-modal').disabled=!canUsePaid||!modalEnabled||!semanticEnabled||modalPending||!$('decision-modal-consent').checked;$('decision-modal-resume').hidden=!modalPending;$('decision-modal-resume').disabled=!canUsePaid||!modalEnabled||!modalPending;
 $('decision-local').disabled=!canSuggest||!localEnabled;
 const chosen=roles.filter(([r])=>selected.has(r)).map(([r])=>r),missing=chosen.filter(r=>!available(r));
 for(const [id,n] of checks)n.disabled=locked||(id==='atlas'&&selected.has('atlas'));
 $('workflow-cost').textContent=chosen.length+' bước · tối đa '+(chosen.length*2)+' lượt nhà cung cấp được giữ trước (hiện 2 lượt/bước). '+(missing.length?'Chưa sẵn sàng: '+missing.join(', '):'Kết nối đã duyệt; chưa kiểm thử tất cả nhà cung cấp.');
 for(const id of ['workflow-goal','workflow-short','workflow-full','workflow-consent','workflow-list','workflow-refresh'])$(id).disabled=locked;
 $('workflow-create').disabled=locked||!enabled||!owner||!$('workflow-consent').checked||chosen.length<2||(decisionNeedsReview&&!$('decision-review').checked)||!!missing.length||!$('workflow-goal').value.trim();
 const n=nextStage(),can=enabled&&!locked&&current&&n?.status==='pending'&&!document.hidden;
 const matches=can&&prepared?.request_id===n.request_id;
 $('workflow-lossless-row').hidden=!losslessAvailable;
 $('workflow-lossless').disabled=!can||!losslessAvailable;
 $('workflow-preview').disabled=!can;
 $('workflow-next').disabled=!matches||!$('workflow-run-consent').checked;
 $('workflow-run-consent').disabled=!matches;
}
function renderRoles(){
 checks.clear();const frag=document.createDocumentFragment();
 for(const [id,name,role] of roles){
  const label=document.createElement('label'),c=document.createElement('input'),body=document.createElement('span'),title=document.createElement('strong'),note=document.createElement('small');
  c.type='checkbox';c.checked=selected.has(id);checks.set(id,c);title.textContent=name+' · '+role;
  const r=rows.get(id);note.textContent=available(id)?routeLabel(r.primary)+(r.auto?' · dự phòng '+routeLabel(r.fallback):''):!readySlot(r?.primary)?slotIssue(r?.primary):'Dự phòng: '+slotIssue(r?.fallback);
  c.onchange=()=>{clearDecision();if(c.checked)selected.add(id);else selected.delete(id);if(selected.size>1)selected.add('atlas');clearConsent();renderRoles()};
  body.append(title,note);label.append(c,body);frag.append(label);
 }
 $('workflow-roles').replaceChildren(frag);controls();
}
const decisionLabels={approved:"Đã phê duyệt",rejected:"Đã từ chối",revision_requested:"Yêu cầu sửa"};
function renderWorkflow(){
 const frag=document.createDocumentFragment(),states={pending:'Chưa chạy',reserved:'Đã giữ lượt · cần kiểm tra',completed:'Đã có bản nháp',review:'Cần kiểm tra',failed:'Thất bại',paused:'Tạm dừng'};
 for(const s of current?.stages||[]){
  const li=document.createElement('li'),head=document.createElement('strong'),note=document.createElement('small');
  li.dataset.state=s.status;head.textContent=(roles.find(x=>x[0]===s.role)?.[1]||s.role)+' · '+(states[s.status]||s.status);
  note.textContent=routeLabel(s.primary)+(Object.hasOwn(decisionLabels,s.decision)?' · '+decisionLabels[s.decision]:'');
  li.append(head,note);
  if(s.has_draft){
   const b=document.createElement('button');b.type='button';b.textContent='Xem bản nháp';b.disabled=busy||running;b.setAttribute('aria-controls','pane-result');
   b.onclick=()=>{if(busy||running||!owner)return;
    const event=new CustomEvent('office:open-agent-draft',{detail:{requestId:s.request_id,owner},cancelable:true});
    if(document.dispatchEvent(event))status('Khung Kết quả chưa sẵn sàng. Bạn có thể mở từ Nhiệm vụ.');
   };li.append(b);
  }
  frag.append(li);
 }
 $('workflow-stages').replaceChildren(frag);
 const stages=current?.stages||[],done=stages.filter(s=>s.status==='completed'&&s.has_draft).length;
 $('workflow-progress-box').hidden=!stages.length;
 $('workflow-progress').max=stages.length||12;$('workflow-progress').value=done;
 $('workflow-progress-text').textContent=stages.length?done+' / '+stages.length+' bước đã có bản nháp':'';
 controls();
}
function resetDecisionReadiness(){
 localEnabled=false;clefEnabled=false;clefApprovalExpired=false;modalEnabled=false;modalPending=false;modalConfigured=false;modalStatus='not_configured';clearDecision();
}
function clearOwner(){scientificProjects.clear();$('workflow-science-project').replaceChildren(new Option('Không sử dụng',''));$('workflow-science-project').value='';$('workflow-science-query').value='';$('workflow-science-record').replaceChildren(new Option('Chọn kết quả',''));
 $('decision-center').hidden=true;$('decision-audit').replaceChildren();
 owner=null;enabled=false;losslessAvailable=false;$('workflow-lossless').checked=false;decisionStoreEnabled=false;decisionSingle=null;reasoningConfigured=false;semanticEnabled=false;decisionRequest=null;decisionNeedsReview=false;$('decision-save').checked=false;$('decision-single').hidden=true;$('decision-history-list').replaceChildren(new Option('Chọn quyết định',''));rows.clear();taskProviders.clear();testProviders.clear();current=null;clearConsent();resetDecisionReadiness();
}
async function verifyOwner(expectedOwner,requiresWorkflow=true){
 const session=await api('status');
 if(!expectedOwner||session.user?.id!==expectedOwner){clearOwner();renderRoles();renderWorkflow();throw Error('Tài khoản đã thay đổi; kiểm tra lại')}
 if(owner!==expectedOwner||(requiresWorkflow&&!enabled))throw Error('Phiên đã thay đổi; kiểm tra lại');
}
async function readWorkflow(id,expectedOwner){
 const r=await api('ai_account_workflow_get',{workflow_id:id});
 await verifyOwner(expectedOwner);
 if(r.workflow?.workflow_id!==id||!Array.isArray(r.workflow.stages))throw Error('Không xác minh được quy trình');
 return r.workflow;
}
async function load(id){
 current=await readWorkflow(id,owner);renderWorkflow();return current;
}
function reportStep(workflow,requestId,message){
 const done=workflow.stages.find(x=>x.request_id===requestId);
 if(!done||done.status==='pending')return false;
 current=workflow;
 if(done.status==='completed'&&done.has_draft){
  status(nextStage()?'Bước '+done.role+' đã có bản nháp. Xem dữ liệu bước tiếp trước khi gửi.':'Các bước đã có bản nháp. Mở Nhiệm vụ để kiểm duyệt.');
 }else status(message||'Quy trình đã dừng tại bước '+done.role+'. Kiểm tra trạng thái; hệ thống không tự gửi lại.');
 return true;
}
function clearDecision(){ pendingDecision=null;$('decision-apply').hidden=true;decisionRequest=null;decisionNeedsReview=false;$('decision-review-label').hidden=true;$('decision-review').checked=false;$('decision-reasoning-consent').checked=false;decisionSingle=null;$('decision-single').hidden=true;$('decision-center').hidden=true; $('decision-clef-consent').checked=false;$('decision-modal-consent').checked=false;$('decision-status').textContent=(clefEnabled?'Clef-Flash đã cấu hình; cần xác nhận gửi mục tiêu.':clefApprovalExpired?'Quyền Free Only của Clef-Flash đã hết hạn. Chưa gửi dữ liệu.':'Office Intelligence Cloud chưa được cấp quyền Free Only.')+' '+(modalEnabled?'Jeeves Modal đã được cấp quyền GPU; cần xác nhận chi phí mỗi lượt.':modalStatus==='maintenance'?'Jeeves Modal đang bảo trì; không gửi yêu cầu.':modalStatus==='approval_expiry_required'?'Jeeves Modal cần thời hạn phê duyệt GPU hợp lệ.':modalStatus==='cost_approval_required'?'Jeeves Modal cần phê duyệt chi phí GPU.':modalStatus==='production_only'?'Jeeves chỉ hỗ trợ Production.':modalStatus==='owner_unavailable'?'Jeeves chưa được cấp quyền cho phiên này.':modalConfigured?'Jeeves Modal đã có cấu hình nhưng chưa bật.':'Jeeves Modal chưa cấu hình.')+' '+'Gợi ý nội bộ không gọi AI.'+(modalPending?' Có lượt Jeeves đang chờ: nhập lại đúng mục tiêu nếu tải lại trang rồi chọn Tiếp tục lấy kết quả.':'');}
function renderIntelligence(result){
 const d=result.intelligence;if(!d||d.version!=='office-decision-1.1.0'||!Array.isArray(d.plan?.steps))return;
 decisionNeedsReview=d.needsReview===true;$('decision-review-label').hidden=!decisionNeedsReview;$('decision-review').checked=false;
 const center=$('decision-center'),summary=$('decision-summary'),plan=$('decision-plan');
 summary.replaceChildren();plan.replaceChildren();
 const fields=[['Ý định',d.intent.label],['Độ phức tạp',d.intent.complexity.level+'/5 · '+d.intent.complexity.label],['Nhân sự chính',d.lead],['Độ tin cậy',Math.round(d.confidence.score*100)+' / 100 · '+(d.confidence.kind==='heuristic'?'quy tắc nội bộ':'model báo cáo')+' · '+(d.confidence.calibrated?'đã hiệu chỉnh':'chưa hiệu chỉnh')],['Nguồn quyết định',d.audit.source+' · '+d.audit.model],['Thời gian',d.metrics.latencyMs+' ms'],['Ngân sách đầu ra',d.plan.outputTokenCeiling===null?'Chờ kết nối được duyệt':d.plan.outputTokenCeiling+' token (mức trần)'],['Hạn mức',d.plan.quota.status==='open_app_quota'?'Ứng dụng không giới hạn; provider vẫn áp hạn mức':d.plan.quota.status==='available'?d.plan.quota.remainingRequests+' yêu cầu còn lại':'Cần kiểm tra'],['Trạng thái',d.needsReview?'Cần duyệt phân tích':'Đã lập đề xuất']];
 for(const [label,value] of fields){const group=document.createElement('div'),dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=label;dd.textContent=String(value);group.append(dt,dd);summary.append(group)}
 for(const step of d.plan.steps){const li=document.createElement('li'),title=document.createElement('strong'),note=document.createElement('p'),criteria=document.createElement('small');
  title.textContent=(roles.find(x=>x[0]===step.role)?.[1]||step.role)+(step.role===d.lead?' · Chủ trì':'');
  note.textContent=step.route.primary?routeLabel(step.route.primary)+' · '+(step.route.status==='configured'?'Đã cấu hình; chưa probe':'Cần kiểm tra cấu hình'):'Chưa có kết nối được duyệt';
  criteria.textContent=(step.selectionReason?step.selectionReason+' · ':'')+(step.fitScore!=null?'Phù hợp '+Math.round(step.fitScore*100)+'/100 (chưa hiệu chỉnh) · ':'')+(step.dependsOn.length?'Sau '+step.dependsOn.join(', '):'Bắt đầu')+' · '+step.completionCriteria.join(' · ');
  li.append(title,note,criteria);
  const ranking=step.route.modelRanking;
  if(ranking){const detail=document.createElement('details'),heading=document.createElement('summary'),body=document.createElement('p');heading.textContent='Lựa chọn model';body.textContent=ranking.recommended?('Đề xuất '+routeLabel(ranking.recommended)+(ranking.configurationChangeRequired?' · cần đổi và duyệt lại kết nối trước khi chạy':'')+(ranking.reason==='unverified_capabilities'?' · thiếu dữ liệu đánh giá năng lực':'')):'Không có model đáp ứng giới hạn đã xác minh';detail.append(heading,body);
   for(const c of ranking.candidates||[]){const line=document.createElement('p');line.textContent=routeLabel(c.connection)+' · '+(c.eligible?'Có thể xem xét':'Không đủ điều kiện')+(c.profile?.contextWindow?' · Context '+c.profile.contextWindow:'')+(c.profile?.latencyMs!=null?' · '+c.profile.latencyMs+' ms':'')+(c.blockedReasons.length?' · '+c.blockedReasons.join(', '):'');detail.append(line)}li.append(detail)}
  plan.append(li);
 }
 $('decision-warnings').textContent=[d.selectionReason,d.plan.budgetNote,...d.warnings,'Context window, quota provider, tốc độ và chất lượng tiếng Việt chưa được đo. Công cụ chỉ là đề xuất, chưa thực thi.'].join(' ');
 const entry=document.createElement('li');entry.textContent=new Date(d.audit.timestamp*1000).toLocaleTimeString('vi-VN')+' · '+d.audit.source+' · '+d.audit.status+' · '+d.audit.decisionId.slice(0,12);$('decision-audit').append(entry);
 while($('decision-audit').children.length>20)$('decision-audit').firstElementChild.remove();
 $('decision-single').hidden=d.plan.steps.length!==1;decisionSingle=d.plan.steps.length===1?{role:d.lead,goal:$('workflow-goal').value}:null;
 center.hidden=false;
}
function applyDecision(result,engine){
 selected.clear();result.roles.forEach(r=>selected.add(r));clearConsent();renderRoles();decisionRequest=result.decisionRecorded===true?result.decisionRequestId:null;pendingDecision=null;$('decision-apply').hidden=true;
 $('decision-status').textContent=(engine==='reasoning'?'Model suy luận Atlas':engine==='clef'?'Clef-Flash':engine==='modal'?'Jeeves Modal':'Quy tắc nội bộ')+' đề xuất: '+result.roles.join(', ')+(enabled?' · Kiểm tra kết nối và xác nhận trước khi tạo kế hoạch.':' · Chỉ gợi ý; bộ điều phối chưa bật.');
}
async function suggest(engine,resume=false){
 const button=$(resume?'decision-modal-resume':engine==='auto'?'decision-auto':engine==='reasoning'?'decision-reasoning':engine==='modal'?'decision-modal':engine==='clef'?'decision-clef':'decision-local');if(button.disabled)return;
 const saveDecision=$('decision-save').checked&&decisionStoreEnabled,reasoningConsent=$('decision-reasoning-consent').checked;
 const goal=$('workflow-goal').value,expectedOwner=owner,clefConsent=$('decision-clef-consent').checked,modalConsent=$('decision-modal-consent').checked;
 busy=true;clearConsent();clearDecision();controls();$('decision-status').textContent='Đang phân loại mục tiêu…';
 const notice=setTimeout(()=>{if(busy&&owner===expectedOwner)$('decision-status').textContent='Đã quá thời gian chờ thông thường; vẫn đợi kết quả, không hủy hoặc gửi lại.'},12000);
 try{
  const requestId=resume?null:crypto.randomUUID();
  let result=resume?await api('ai_account_decision_poll',{goal,expected_owner:expectedOwner}):await api('ai_account_decision',{engine,goal,expected_owner:expectedOwner,protocol:'office.p11.v2',request_id:requestId,...(saveDecision?{save_decision:true,allow_cache:engine==='local'}:{}),...(engine==='auto'?{clef_consent:clefConsent,free:true}:engine==='reasoning'?{reasoning_consent:reasoningConsent,free:true}:engine==='modal'?{modal_consent:modalConsent,modal_async:true}:engine==='clef'?{clef_consent:clefConsent,free:true}: {})});
  // Each continuation is a read of the original Modal call; no second POST.
  if(engine==='modal'){
   modalPending=result.status==='pending';
   for(let poll=0;modalPending&&poll<4;poll++){
    $('decision-status').textContent='Jeeves đang xử lý nền; đang lấy kết quả của đúng lượt đã gửi…';
    await verifyOwner(expectedOwner,true);
    if(document.hidden||$('workflow-goal').value!==goal)break;
    result=await api('ai_account_decision_poll',{goal,expected_owner:expectedOwner});
    modalPending=result.status==='pending';
   }
   if(modalPending){$('decision-status').textContent='Lượt Jeeves còn chờ. Chọn Tiếp tục lấy kết quả; không gửi GPU mới.';return}
  }
  await verifyOwner(expectedOwner,engine==='modal');if(document.hidden||$('workflow-goal').value!==goal)throw Error('Mục tiêu hoặc trang đã thay đổi');
  renderIntelligence(result);
  if(!['ready','review'].includes(result.status)||(engine==='auto'?!['local','clef'].includes(result.source):result.source!==engine)||result.advisory!==true||!Array.isArray(result.roles)||(result.roles.length>1&&result.roles[0]!=='atlas')||result.roles.length<1||new Set(result.roles).size!==result.roles.length||!result.roles.every(x=>roles.some(([r])=>r===x)))throw Error(result.message||'Chưa xác minh được gợi ý');
  if(result.status==='review'||result.intelligence?.needsReview){pendingDecision=result;$('decision-apply').hidden=false;$('decision-status').textContent='Phân tích còn điểm chưa chắc chắn. Rà soát thông tin, đánh dấu xác nhận rồi áp dụng đội hình; chưa gọi Agent.';return}
  applyDecision(result,result.source);
 }catch(e){$('decision-status').textContent=e.message+' · Không tự gửi lại.'}
 finally{clearTimeout(notice);busy=false;controls()}
}

$('decision-single').onclick=()=>{
 if($('decision-single').disabled||!decisionSingle)return;
 $('agent-role').value=decisionSingle.role;$('agent-role').dispatchEvent(new Event('change',{bubbles:true}));
 $('prompt').value=decisionSingle.goal;$('prompt').dispatchEvent(new Event('input',{bubbles:true}));$('prompt').focus();if(decisionRequest)document.dispatchEvent(new CustomEvent('office:decision-handoff',{detail:{requestId:decisionRequest,owner,role:decisionSingle.role,goal:decisionSingle.goal}}));
};
$('decision-history').onclick=async()=>{
 if($('decision-history').disabled)return;const expectedOwner=owner;busy=true;controls();
 try{const r=await api('ai_account_decision_history');await verifyOwner(expectedOwner,false);const list=$('decision-history-list');list.replaceChildren(new Option('Chọn quyết định',''));for(const d of r.decisions||[])list.add(new Option(new Date(d.created_at*1000).toLocaleString('vi-VN')+' · '+d.state,d.request_id));$('decision-status').textContent='Đã tải lịch sử; chọn một quyết định để xem, không tự thực thi.'}
 catch(e){$('decision-status').textContent=e.message}finally{busy=false;controls()}
};
$('decision-history-list').onchange=async()=>{
 const request_id=$('decision-history-list').value;if(!request_id||busy||running)return;const expectedOwner=owner;busy=true;clearDecision();controls();
 try{const r=await api('ai_account_decision_get',{request_id});await verifyOwner(expectedOwner,false);if(!r.decision?.result)throw Error('Quyết định đã hết hạn hoặc chưa có kết quả');if(!r.decision.result.plan){$('decision-status').textContent=(r.decision.result.warnings||['Phân tích đã thất bại']).join(' ');return}renderIntelligence({intelligence:r.decision.result});decisionSingle=null;decisionNeedsReview=false;$('decision-review-label').hidden=true;$('decision-single').hidden=true;$('decision-status').textContent='Bản phân tích đã lưu · chỉ xem. Phân tích lại mục tiêu hiện tại trước khi tạo kế hoạch.'}
 catch(e){$('decision-status').textContent=e.message}finally{busy=false;controls()}
};
$('decision-apply').onclick=()=>{if($('decision-apply').disabled||!pendingDecision)return;applyDecision(pendingDecision,pendingDecision.source);controls()};
$('decision-auto').onclick=()=>suggest('auto');
$('decision-reasoning').onclick=()=>suggest('reasoning');$('decision-reasoning-consent').onchange=controls;$('decision-review').onchange=controls;
$('decision-clef').onclick=()=>suggest('clef');$('decision-clef-consent').onchange=controls;
$('decision-modal').onclick=()=>suggest('modal');$('decision-modal-resume').onclick=()=>suggest('modal',true);$('decision-modal-consent').onchange=controls;
$('decision-local').onclick=()=>suggest('local');
async function refresh(){
 if(busy||running)return;
 const id=current?.workflow_id||$('workflow-list').value,epoch=sessionEpoch;
 busy=true;clearOwner();renderRoles();renderWorkflow();status('Đang kiểm tra tài khoản và cấu hình…');
 $('workflow-list').replaceChildren(new Option('Chọn quy trình đã lưu',''));
 try{
  const idFromSession=(await api('status')).user?.id;
  if(epoch!==sessionEpoch)return;
  if(typeof idFromSession!=='string'||!idFromSession)throw Error('Cần đăng nhập để kiểm tra cấu hình');
  owner=idFromSession;
  try{
   const decision=await api('ai_account_decision_status');await verifyOwner(idFromSession,false);
   localEnabled=decision.localEnabled===true;clefEnabled=decision.clefEnabled===true;clefApprovalExpired=decision.clefStatus==='approval_expired';modalEnabled=decision.modalEnabled===true&&decision.modalStatus!=='maintenance';modalConfigured=decision.modalConfigured===true;modalPending=decision.modalPending===true;modalStatus=decision.modalStatus||'not_configured';semanticEnabled=decision.semanticEnabled===true;decisionStoreEnabled=decision.storeEnabled===true;reasoningConfigured=decision.reasoningConfigured===true;
  }catch(e){resetDecisionReadiness();if(owner!==idFromSession)throw e}
  clearDecision();
  const list=await api('ai_account_workflow_list');
  if(epoch!==sessionEpoch)return;
  if(list.enabled!==true){status('Bộ điều phối chưa bật trên máy chủ.');return}
  const v=await api('ai_account_vault_list');
  if(epoch!==sessionEpoch)return;
  if(v.enabled!==true||v.owner_id!==owner||v.owner_id!==list.owner_id)throw Error('Không xác minh được tài khoản');
  const active=v.providers??legacyProviders,tests=v.testProviders??active;
  if(!Array.isArray(active)||!active.every(p=>typeof p==='string')||!Array.isArray(tests)||!tests.every(p=>typeof p==='string')||!active.every(p=>tests.includes(p)))throw Error('Danh sách nhà cung cấp không hợp lệ');
  taskProviders=new Set(active);testProviders=new Set(tests);rows=new Map(v.roles.map(x=>[x.role,x]));enabled=true;losslessAvailable=list.compact_context===true;
  const el=$('workflow-list');
  for(const w of list.workflows||[])el.add(new Option(w.goal.slice(0,100),w.workflow_id));
  if((list.workflows||[]).some(w=>w.workflow_id===id)){el.value=id;await load(id);if(epoch!==sessionEpoch)return}
  status('Cấu hình đã tải. Chọn nhân sự và tạo kế hoạch hoặc mở quy trình đã lưu.');
 }catch(e){clearOwner();status(e.message)}
 finally{busy=false;renderRoles();renderWorkflow()}
}
$('workflow-panel').addEventListener('toggle',()=>{if($('workflow-panel').open&&!enabled&&!localEnabled&&!clefEnabled&&!busy)refresh()});
$('workflow-refresh').onclick=refresh;
$('workflow-short').onclick=()=>{selected.clear();core.forEach(r=>selected.add(r));clearConsent();renderRoles()};
$('workflow-full').onclick=()=>{selected.clear();roles.forEach(([r])=>selected.add(r));clearConsent();renderRoles()};
$('workflow-goal').oninput=()=>{clearConsent();clearDecision();controls()};
$('workflow-consent').onchange=controls;$('workflow-run-consent').onchange=controls;
$('workflow-create').onclick=async()=>{
 if($('workflow-create').disabled)return;
 const chosen=roles.filter(([r])=>selected.has(r)).map(([r])=>r),revisions=Object.fromEntries(chosen.map(r=>[r,rows.get(r).revision]));
 const data={...(decisionRequest?{decision_request_id:decisionRequest}:{}),goal:$('workflow-goal').value.trim(),roles:chosen,revisions,expected_owner:owner,consent:true,free:true,save_history:true};
 const signature=JSON.stringify(data);if(signature!==createSignature){createdId=crypto.randomUUID();createSignature=signature}
 const expectedEpoch=sessionEpoch,expectedOwner=owner;
 busy=true;clearConsent();controls();status('Đang lưu kế hoạch; chưa gọi AI…');
 try{
  const r=await api('ai_account_workflow_create',{...data,workflow_id:createdId});
  if(sessionEpoch!==expectedEpoch||owner!==expectedOwner)return;
  if(r.workflow?.workflow_id!==createdId)throw Error('Chưa xác minh được kế hoạch');
  current=r.workflow;const el=$('workflow-list');if(!Array.from(el.options).some(o=>o.value===createdId))el.add(new Option(current.goal.slice(0,100),createdId));el.value=createdId;
  status('Kế hoạch đã lưu. Xem danh sách các bước và xác nhận trước khi chạy.');
 }catch(e){status(e.message+' · kiểm tra lại danh sách nếu chưa rõ kết quả')}
 finally{busy=false;renderWorkflow()}
};
$('workflow-list').onchange=async()=>{
 if(busy||running)return;const id=$('workflow-list').value;current=null;clearConsent();if(!id){renderWorkflow();return}
 busy=true;controls();try{await load(id);status('Đã tải quy trình; kiểm tra trạng thái trước khi tiếp tục.')}catch(e){status(e.message)}finally{busy=false;renderWorkflow()}
};

function scienceSpec(){
 const id=$('workflow-science-project').value;
 if(!id)return null;
 const project=scientificProjects.get(id);
 if(!project)throw Error('Tải lại dự án khoa học');
 const operation=$('workflow-science-operation').value,query=$('workflow-science-query').value.trim();
 return {id,revision:project.revision,operation,...(operation==='record'?{record_id:$('workflow-science-record').value}:operation==='review'?{}:{query})};
}
$('workflow-science-load').onclick=async()=>{
 if(busy||running||!owner)return;
 const expected=owner;busy=true;clearPreview();controls();
 try{
  const data=await api('list');await verifyOwner(expected,false);
  scientificProjects=new Map((data.projects||[]).filter(p=>typeof p.id==='string'&&Number.isSafeInteger(p.revision)).map(p=>[p.id,p]));
  const select=$('workflow-science-project');select.replaceChildren(new Option('Không sử dụng',''));for(const p of scientificProjects.values())select.add(new Option((p.topic||'Dự án')+' · v'+p.revision,p.id));
  select.value='';status('Đã tải dự án; chọn nguồn và xem trước bước AI.');
 }catch(e){status(e.message)}finally{busy=false;controls()}
};
$('workflow-science-project').onchange=async()=>{
 if(busy||running)return;
 clearPreview();const id=$('workflow-science-project').value,expected=owner,el=$('workflow-science-record');el.replaceChildren(new Option('Chọn kết quả',''));
 if(!id){controls();return}
 busy=true;controls();
 try{const r=await api('get',{id});await verifyOwner(expected,false);if(r.project?.id!==id||!Number.isSafeInteger(r.project.revision))throw Error('Không xác minh được dự án');
 scientificProjects.set(id,r.project);for(const row of r.project.scientific_records||[])el.add(new Option(row.operation+' · v'+row.project_revision,row.record_id));
 status('Đã tải phiên bản và kết quả nghiên cứu của dự án.');
 }catch(e){$('workflow-science-project').value='';status(e.message)}finally{busy=false;controls()}
};
for(const id of ['workflow-science-project','workflow-science-operation','workflow-science-query','workflow-science-record'])$(id).oninput=()=>{clearPreview();controls()};

$('workflow-lossless').onchange=()=>{clearPreview();controls()};
$('workflow-preview').onclick=async()=>{
 if($('workflow-preview').disabled)return;
 const id=current.workflow_id,stage=nextStage(),expectedOwner=owner;
 busy=true;clearPreview();controls();
 try {
  const scientific_context=scienceSpec(),context_mode=losslessAvailable&&$('workflow-lossless').checked?'lossless':null;
  const r=await api('ai_account_workflow_preview',{workflow_id:id,request_id:stage.request_id,expected_owner:expectedOwner,...(scientific_context?{scientific_context}:{}),...(context_mode?{context_mode}:{})});
  const session=await api('status');if(session.user?.id!==expectedOwner||owner!==expectedOwner||current?.workflow_id!==id||document.hidden)throw Error('Tài khoản hoặc trang đã thay đổi; kiểm tra lại');
  if(r.status!=='ready'||r.request_id!==stage.request_id||typeof r.prompt!=='string'||!r.primary||!(/^[a-f0-9]{64}$/).test(r.input_sha256))throw Error(r.message||'Chưa xác minh được dữ liệu');
  const route=s=>s.provider+' / '+s.model;
  prepared={...r,scientific_context,context_mode};
  $('workflow-input').textContent='Kết nối chính: '+route(r.primary)+(r.fallback?' · dự phòng khi gặp 429: '+route(r.fallback):'')+'\n\n'+r.prompt;
  $('workflow-input').hidden=false;status('Chưa gửi dữ liệu. Xem và xác nhận nội dung của bước này.');
 }catch(e){status(e.message)}
 finally{busy=false;controls()}
};
$('workflow-next').onclick=async()=>{
 if($('workflow-next').disabled)return;
 const id=current.workflow_id,stage=nextStage(),expectedOwner=owner,input_sha256=prepared.input_sha256,scientific_context=prepared.scientific_context,context_mode=prepared.context_mode;
 running=true;clearPreview();renderWorkflow();
 const stopNotice=taskWaitNotice(stage.role,seconds=>{if(running&&owner===expectedOwner&&current?.workflow_id===id)status('Đã chờ '+seconds+' giây · '+stage.role+' vẫn đang xử lý. Đợi bản nháp trước khi chuyển bước.');});
 try{
  status('Đang thực hiện '+stage.role+'; không gửi lại nếu chưa rõ kết quả.');
  const r=await api('ai_account_workflow_step',{workflow_id:id,request_id:stage.request_id,expected_owner:expectedOwner,consent:true,input_sha256,...(scientific_context?{scientific_context}:{}),...(context_mode?{context_mode}:{})});
  stopNotice();
  await verifyOwner(expectedOwner);
  if(r.workflow?.workflow_id!==id||!Array.isArray(r.workflow.stages))throw Error('Chưa xác minh được trạng thái');
  if(r.code==='context_budget_exceeded'&&r.dispatched===false){current=r.workflow;status(r.message);return}
  if(!reportStep(r.workflow,stage.request_id,r.message)){
   current=null;status(r.message||'Chưa xác minh được bước. Bấm Kiểm tra cấu hình; hệ thống không tự gửi lại.');
  }
 }catch(e){
  stopNotice();
  current=null;
  // A lost HTTP response does not establish whether the provider call ran.
  // Reconcile the original stage from Cloud once, without sending anything to AI.
  if(enabled&&owner===expectedOwner){
   try{
    if(reportStep(await readWorkflow(id,expectedOwner),stage.request_id))return;
   }catch(recovery){if(owner===null){status(recovery.message);return}}
  }
  status(e.message+' · Bấm Kiểm tra cấu hình trước khi tiếp tục. Hệ thống không tự gửi lại.');
 }
 finally{stopNotice();running=false;renderWorkflow()}
};
window.addEventListener('pagehide',()=>{sessionEpoch++;clearOwner();renderRoles();renderWorkflow()});
window.addEventListener('pageshow',e=>{if(e.persisted){clearOwner();renderRoles();renderWorkflow();if($('workflow-panel').open&&!running&&!busy)refresh()}});
document.addEventListener('visibilitychange',()=>{if(document.hidden){clearConsent();clearDecision()}controls()});
renderRoles();renderWorkflow();

// Dynamic import may complete after the first toggle event.
if($('workflow-panel').open&&!busy)refresh();
