// Account-scoped AI: no browser credentials, prompt persistence or automatic replay.
const $=id=>document.getElementById(id);
const out=$('live-result'),go=$('live-run'),task=$('live-task'),consent=$('live-consent'),check=$('live-check'),refresh=$('live-refresh'),health=$('live-health'),approved=$('live-approved'),modeControl=$('live-mode');
const pendingKey='awo-ai-account-pending-v1';
let ready=false,last=null,busy=false,checking=false,catalog=[],statusRole=null,vaultMode=false,savedRoute=null,vaultOwner=null,vaultRevision=null;
let heldReview=null;

function trackProgress(id,read,render){
 let stopped=false,timer=null,count=0;
 async function tick(){
  if(stopped||last!==id||++count>50)return;
  try{const {task}=await read(id);if(!stopped&&last===id&&task?.request_id===id&&task.status==='reserved'&&typeof task.draft==='string'&&task.draft.trim())render(task.draft)}catch{}
  if(!stopped&&last===id)timer=setTimeout(tick,4000);
 }
 timer=setTimeout(tick,4000);
 return ()=>{stopped=true;clearTimeout(timer)};
}
function recoveredDraft(task){
 if(!task?.draft||typeof task.draft!=='string')return '';
 return (task.status==='completed'?'BẢN NHÁP ĐÃ LƯU — CẦN DUYỆT':'NỘI DUNG ĐÃ LƯU MỘT PHẦN — CHƯA HOÀN CHỈNH, KHÔNG ĐƯỢC PHÊ DUYỆT')+'\n\n'+task.draft;
}


function diagnosticText(data){
 const d=data?.diagnostic||data?.attempts?.at(-1)?.diagnostic;
 if(!d||typeof d!=='object')return '';
 const fields=[];
 if(Number.isInteger(d.http_status))fields.push('HTTP '+d.http_status);
 if(typeof d.code==='string')fields.push('Mã: '+d.code);
 if(typeof d.finish_reason==='string')fields.push('Finish: '+d.finish_reason);
 if(Number.isFinite(d.elapsed_ms))fields.push((d.elapsed_ms/1000).toFixed(2)+' giây');
 for(const [key,label] of [['prompt_tokens','Input'],['completion_tokens','Output'],['reasoning_tokens','Thinking']])if(Number.isInteger(d.usage?.[key]))fields.push(label+': '+d.usage[key]+' token');
 return fields.length?'\n\nChẩn đoán kỹ thuật · '+fields.join(' · '):'';
}
function quotaHint(data){
 const q=data?.quota;
 if(!Number.isSafeInteger(q?.nextAvailableAt)||q.nextAvailableAt<=0)return '';
 return ' · Dự kiến mở lại: '+new Date(q.nextAvailableAt*1000).toLocaleString('vi-VN',{timeZone:'Asia/Ho_Chi_Minh'})+' (GMT+7)';
}
function incompleteText(data){
 return (data.message||data.status||'Không hoàn tất')+(typeof data.partial_text==='string'&&data.partial_text.trim()?'\n\nNỘI DUNG MỘT PHẦN — CHƯA HOÀN CHỈNH, KHÔNG ĐƯỢC PHÊ DUYỆT\n'+data.partial_text:'')+diagnosticText(data);
}

const currentRole=()=>$('person-name').textContent.trim().toLowerCase();
try{const v=sessionStorage.getItem(pendingKey);if(/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(v||''))last=v}catch{}
function remember(id){last=id;try{if(id)sessionStorage.setItem(pendingKey,id);else sessionStorage.removeItem(pendingKey)}catch{}}
function result(state,message){out.dataset.state=state;out.textContent=message}
function setHealth(state,message){health.dataset.state=state;health.textContent=message}
async function post(data){
 const r=await fetch('./api/cloud',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 const j=await r.json();if(!r.ok)throw Error(j.error||'Cloud chưa sẵn sàng');return j;
}
function slot(name){return Object.fromEntries(['provider','model','connection'].map(f=>[f,$(name+'-'+f).value.trim()]))}
const same=(a,b)=>a.provider===b.provider&&a.model===b.model&&a.connection===b.connection;
const empty=s=>!s.provider&&!s.model&&!s.connection;
function validSlots(){
 const p=slot('primary'),f=slot('fallback'),auto=$('auto').checked;
 return statusRole===currentRole()&&$('settings-form').dataset.vaultBusy!=='1'&&$('settings-form').dataset.vaultDirty!=='1'&&catalog.some(x=>same(x,p))&&(!auto||empty(f)||catalog.some(x=>same(x,f)))&&(!vaultMode||(savedRoute&&same(savedRoute.primary||{},p)&&auto===savedRoute.auto&&(!auto||same(savedRoute.fallback||{},f))));
}
function controls(){
 $('live-save-history').disabled=busy||checking||modeControl.value!=='task';
 go.disabled=!ready||busy||checking||!!last||!validSlots()||!consent.checked||!$('free').checked||(modeControl.value==='task'&&!task.value.trim());
 check.disabled=!last||busy||checking;refresh.disabled=busy||checking;
}
async function status(){
 if(busy||checking)return;
 const role=currentRole();checking=true;ready=false;catalog=[];statusRole=null;controls();setHealth('pending','Đang kiểm tra tài khoản và hạn mức…');
 try{
  const j=await post({action:'ai_account_status',role});
  if(j.freeOnly!==true||typeof j.enabled!=='boolean')throw Error('Trạng thái AI không hợp lệ');
  statusRole=role;vaultMode=j.vault===true;savedRoute=j.savedRoute||null;vaultOwner=j.vaultOwner;vaultRevision=j.vaultRevision;
  catalog=Array.isArray(j.approvedConnections)?j.approvedConnections.filter(x=>x&&['provider','model','connection'].every(k=>typeof x[k]==='string')):[];
  ready=j.enabled===true&&j.code==='ready'&&catalog.length>0&&Number.isInteger(j.remainingRequests)&&j.remainingRequests>0;
  setHealth(ready?'ready':'locked',ready?'Đã xác thực · '+j.remainingRequests+' yêu cầu còn lại theo hạn mức ứng dụng; chưa kiểm chứng provider.':(j.reason||'AI chưa được bật.')+quotaHint(j));
  approved.textContent=catalog.length?'Kết nối được duyệt: '+catalog.map(x=>x.provider+' / '+x.model+' / '+x.connection).join(' · '):'Chưa có kết nối được duyệt cho tài khoản.';
 }catch(e){setHealth('error',e.message+' — kiểm tra đăng nhập Cloud và cấu hình.');approved.textContent='Không xác minh được kết nối.'}
 finally{checking=false;controls();if(currentRole()!==role)status()}
}
go.addEventListener('click',async()=>{
 if(go.disabled||busy||checking||last||!validSlots()||!consent.checked||!$('free').checked)return;
 const mode=modeControl.value,role=$('person-name').textContent.trim().toLowerCase();
 const payload={...(vaultMode?{vault_owner:vaultOwner,vault_revision:vaultRevision}:{}),role,mode,primary:slot('primary'),fallback:slot('fallback'),auto:$('auto').checked,free:true,consent:true,task:mode==='task'?task.value:'',save_history:mode==='task'&&$('live-save-history').checked};
 heldReview=null;remember(crypto.randomUUID());busy=true;consent.checked=false;controls();result('pending','Đang gửi yêu cầu có giới hạn…');
 const stopProgress=payload.save_history&&payload.primary.provider==='Google Gemini'?trackProgress(last,id=>post({action:'ai_account_task',request_id:id}),text=>result('pending','ĐANG NHẬN NỘI DUNG · CHƯA HOÀN CHỈNH\n\n'+text)):()=>{};
 try{
  const j=await post({action:'ai_account_run',request_id:last,payload});stopProgress();
  result(j.status==='completed'?'success':'error',j.status==='completed'?'API thật · '+j.provider+' · '+j.model+'\n\n'+j.text+'\n\nBản nháp · cần người dùng duyệt.'+diagnosticText(j):incompleteText(j));
  const terminal=['completed','failed','paused'];
  if(terminal.includes(j.status)&&(!j.reservation||terminal.includes(j.reservation)||j.reservation==='quota_exhausted'))remember(null);
  else {if(j.status==='review')heldReview={id:last,text:out.textContent};result('error',out.textContent+'\nYêu cầu '+last+' cần kiểm tra; không tự gửi lại.');}
 }catch(e){result('error',e.message+'\nYêu cầu '+last+' chưa xác định. Kiểm tra trạng thái, không gửi lại.')}
 finally{stopProgress();busy=false;consent.checked=false;await status()}
});
check.addEventListener('click',async()=>{
 if(!last||busy||checking)return;
 busy=true;controls();
 try{
  const j=await post({action:'ai_account_get',request_id:last});
  result(j.status==='completed'?'success':'pending','Yêu cầu '+last+' · '+j.status+(j.status==='completed'?' — đã ghi nhận hoàn tất; nội dung không lưu trên ledger.':' — không tự gửi lại.'));
  let restored='';
  if(['review','reserved','completed'].includes(j.status)){
   try{const {task}=await post({action:'ai_account_task',request_id:last});if(task?.request_id===last)restored=recoveredDraft(task)}catch{}
   if(restored)result(j.status==='completed'?'success':'pending',restored);
  }
  // Only release the browser lock after the server confirms a stored final state.
  // A new request still requires new consent, ID and quota; never replay the old ID.
  if(j.status==='review'){const prior=heldReview?.id===last?heldReview.text+'\n\n':restored?restored+'\n\n':'';result('error',prior+'Yêu cầu '+last+' đã kết thúc nhưng chưa có kết quả hoàn chỉnh. Hạn mức cũ vẫn được giữ; có thể tạo yêu cầu mới sau khi xác nhận.');heldReview=null;remember(null);consent.checked=false;}
  else if(['completed','failed','paused'].includes(j.status)){remember(null);consent.checked=false;}
 }catch(e){result('error',e.message+' · Yêu cầu '+last)}
 finally{busy=false;await status()}
});
function invalidateConsent(){consent.checked=false;controls()}
modeControl.addEventListener('change',()=>{task.hidden=modeControl.value!=='task';$('live-save-wrap').hidden=task.hidden;if(task.hidden)$('live-save-history').checked=false;invalidateConsent()});
$('live-save-history').addEventListener('change',invalidateConsent);
task.addEventListener('input',invalidateConsent);
$('settings-form').addEventListener('input',invalidateConsent);
$('settings-form').addEventListener('change',invalidateConsent);
$('settings-form').addEventListener('office-vault-change',()=>{invalidateConsent();if($('settings-form').dataset.vaultBusy!=='1')status()});
$('people').addEventListener('click',e=>{if(!e.target.closest('button[data-index]'))return;task.value='';invalidateConsent();if(!busy&&!last)result('idle','Chưa chạy. Kết quả chỉ là bản nháp, cần duyệt.')});
consent.addEventListener('change',controls);
refresh.addEventListener('click',status);
task.hidden=modeControl.value!=='task';$('live-save-wrap').hidden=task.hidden;
if(last)result('pending','Yêu cầu '+last+' chưa xác định; hãy kiểm tra trạng thái, không tự gửi lại.');
controls();status();
