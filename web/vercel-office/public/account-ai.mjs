// Account-scoped AI: no browser credentials, prompt persistence or automatic replay.
const $=id=>document.getElementById(id);
const out=$('live-result'),go=$('live-run'),task=$('live-task'),consent=$('live-consent'),check=$('live-check'),refresh=$('live-refresh'),health=$('live-health'),approved=$('live-approved'),modeControl=$('live-mode');
const pendingKey='awo-ai-account-pending-v1';
let ready=false,testReady=false,testSeparate=false,last=null,busy=false,checking=false,catalog=[],testCatalog=[],statusRole=null,vaultMode=false,savedRoute=null,vaultOwner=null,vaultRevision=null;
let heldReview=null;

import {trackProgress,recoveredDraft,diagnosticText,quotaHint,incompleteText} from './ai-task-shared.mjs?v=1';

const currentRole=()=>$('person-name').textContent.trim().toLowerCase();
try{const v=sessionStorage.getItem(pendingKey);if(/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/.test(v||''))last=v}catch{}
function remember(id){last=id;try{if(id)sessionStorage.setItem(pendingKey,id);else sessionStorage.removeItem(pendingKey)}catch{}}
function result(state,message){out.dataset.state=state;out.textContent=message}
function setHealth(state,message){health.dataset.state=state;health.textContent=message}
async function post(data){
 const controller=new AbortController(),timeout=setTimeout(()=>controller.abort(),data.action==='ai_account_run'?195000:12000);
 try{
  const r=await fetch('./api/cloud',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify(data),signal:controller.signal});
  let j;try{j=await r.json();if(!j||typeof j!=='object'||Array.isArray(j))throw Error('Invalid response')}catch(e){if(e.name==='AbortError')throw e;throw Error('Máy chủ chưa trả dữ liệu hợp lệ.')}if(!r.ok)throw Error(j.error||'Cloud chưa sẵn sàng');return j;
 }catch(e){if(e.name==='AbortError')throw Error('Hết thời gian chờ; có thể kiểm tra trạng thái hoặc chủ động gửi lượt mới.');throw e}
 finally{clearTimeout(timeout)}
}
function slot(name){return Object.fromEntries(['provider','model','connection'].map(f=>[f,$(name+'-'+f).value.trim()]))}
const same=(a,b)=>a.provider===b.provider&&a.model===b.model&&a.connection===b.connection;
const empty=s=>!s.provider&&!s.model&&!s.connection;
function validSlots(){
 const p=slot('primary'),f=slot('fallback'),auto=$('auto').checked,allowed=modeControl.value==='test'?testCatalog:catalog;
 return statusRole===currentRole()&&$('settings-form').dataset.vaultBusy!=='1'&&$('settings-form').dataset.vaultDirty!=='1'&&allowed.some(x=>same(x,p))&&(!auto||empty(f)||allowed.some(x=>same(x,f)))&&(!vaultMode||(savedRoute&&same(savedRoute.primary||{},p)&&auto===savedRoute.auto&&(!auto||same(savedRoute.fallback||{},f))));
}
function controls(){
 $('live-save-history').disabled=busy||checking||modeControl.value!=='task';
 go.disabled=!(modeControl.value==='test'?testReady:ready)||busy||checking||!validSlots()||!consent.checked||!$('free').checked||(modeControl.value==='task'&&!task.value.trim());
 go.textContent=busy?'Đang xử lý…':last?'Gửi lượt mới (có thể trùng)':modeControl.value==='test'?'Chạy thử bằng dữ liệu mẫu':'Gửi nhiệm vụ thật';
 check.disabled=!last||busy||checking;refresh.disabled=busy||checking;
}
async function status(){
 if(busy||checking)return;
 const role=currentRole();checking=true;ready=false;testReady=false;testSeparate=false;catalog=[];testCatalog=[];statusRole=null;controls();setHealth('pending','Đang kiểm tra tài khoản và trạng thái AI…');
 try{
  const j=await post({action:'ai_account_status',role});
  if(j.freeOnly!==true||typeof j.enabled!=='boolean')throw Error('Trạng thái AI không hợp lệ');
  statusRole=role;vaultMode=j.vault===true;savedRoute=j.savedRoute||null;vaultOwner=j.vaultOwner;vaultRevision=j.vaultRevision;
  catalog=Array.isArray(j.approvedConnections)?j.approvedConnections.filter(x=>x&&['provider','model','connection'].every(k=>typeof x[k]==='string')):[];
  testCatalog=Array.isArray(j.approvedTestConnections)?j.approvedTestConnections.filter(x=>x&&['provider','model','connection'].every(k=>typeof x[k]==='string')):catalog;
  ready=j.enabled===true&&j.code==='ready'&&catalog.length>0&&(j.taskNoAppRateLimit===true&&j.remainingRequests===null||Number.isInteger(j.remainingRequests)&&j.remainingRequests>0);
  testSeparate=j.testSeparate===true;
  testReady=(testSeparate?j.testEnabled===true:ready)&&testCatalog.length>0;
  const taskNote=ready?(j.taskNoAppRateLimit===true?'Đã xác thực · Nhiệm vụ AI không giới hạn lượt từ website; quota provider vẫn áp dụng.':'Đã xác thực · '+j.remainingRequests+' nhiệm vụ còn lại; chưa kiểm chứng provider.'):(j.reason||'AI chưa được bật.')+quotaHint(j);
  setHealth(ready||testReady?'ready':'locked',taskNote+(testSeparate?(testReady?(j.testNoAppRateLimit===true?' · Kiểm tra API không giới hạn lượt từ website, không trừ quota nhiệm vụ.':' · Kiểm tra riêng khả dụng, không trừ quota nhiệm vụ.'):' · Kiểm tra riêng chưa sẵn sàng.'):''));

  approved.textContent=testCatalog.length?'Kết nối được duyệt: '+testCatalog.map(x=>x.provider+' / '+x.model+' / '+x.connection+(catalog.some(c=>same(c,x))?'':' · Chỉ kiểm tra mẫu')).join(' · '):'Chưa có kết nối được duyệt cho tài khoản.';
 }catch(e){setHealth('error',e.message+' — kiểm tra đăng nhập Cloud và cấu hình.');approved.textContent='Không xác minh được kết nối.'}
 finally{checking=false;controls();if(currentRole()!==role)status()}
}
go.addEventListener('click',async()=>{
 if(go.disabled||busy||checking||!validSlots()||!consent.checked||!$('free').checked)return;
 const mode=modeControl.value,role=$('person-name').textContent.trim().toLowerCase();
 const payload={...(vaultMode?{vault_owner:vaultOwner,vault_revision:vaultRevision}:{}),role,mode,primary:slot('primary'),fallback:slot('fallback'),auto:$('auto').checked,free:true,consent:true,task:mode==='task'?task.value:'',save_history:mode==='task'&&$('live-save-history').checked};
 const prior=last;
 heldReview=null;remember(crypto.randomUUID());busy=true;consent.checked=false;controls();result('pending','Đang gửi yêu cầu mới '+last+(prior?' · Lượt trước '+prior+' chưa rõ; lượt mới có thể dùng thêm quota.':'')+'…');
 const progressId=last;
 const stopProgress=payload.save_history&&payload.primary.provider==='Google Gemini'?trackProgress(last,id=>post({action:'ai_account_task',request_id:id}),text=>result('pending','ĐANG NHẬN NỘI DUNG · CHƯA HOÀN CHỈNH\n\n'+text),()=>last===progressId):()=>{};
 try{
  const j=await post({action:'ai_account_run',request_id:last,payload});stopProgress();
  result(j.status==='completed'?'success':'error',j.status==='completed'?'API thật · '+j.provider+' · '+j.model+'\n\n'+j.text+(mode==='test'?'\n\nKiểm tra kết nối thành công'+(testSeparate?' · không trừ quota nhiệm vụ.':'.'):'\n\nBản nháp · cần người dùng duyệt.')+diagnosticText(j):incompleteText(j));
  const terminal=['completed','failed','paused'];
  if(j.recorded===true&&j.request_id===last&&[...terminal,'review'].includes(j.status)){
   if(j.status==='review')result('error',out.textContent+'\nYêu cầu '+last+' đã kết thúc; có thể gửi lượt mới sau khi xác nhận.');
   remember(null);
  }else if(j.recorded!==false&&terminal.includes(j.status)&&(!j.reservation||terminal.includes(j.reservation)||['quota_exhausted','test_rate_limited'].includes(j.reservation)))remember(null);
  else {if(j.status==='review')heldReview={id:last,text:out.textContent};result('error',out.textContent+'\nYêu cầu '+last+' chưa xác nhận hoàn tất. Có thể kiểm tra hoặc xác nhận gửi lượt mới; không tự gửi lại.');}
 }catch(e){result('error',e.message+'\nYêu cầu '+last+' chưa xác định. Kiểm tra trạng thái, không gửi lại.')}
 finally{stopProgress();busy=false;consent.checked=false;await status();if(last)await recover(false)}
});
async function recover(refreshAfter=true){
 if(!last||busy||checking)return;
 busy=true;controls();
 try{
  const j=await post({action:'ai_account_get',request_id:last});
  const priorText=heldReview?.id===last?heldReview.text+'\n\n':'';
  result(j.status==='completed'?'success':'pending',priorText+'Yêu cầu '+last+' · '+j.status+(j.status==='completed'?' — đã ghi nhận hoàn tất; nội dung không lưu trên ledger.':' — có thể kiểm tra hoặc xác nhận gửi lượt mới; không tự gửi lại.'));
  let restored='';
  if(['review','reserved','completed'].includes(j.status)){
   try{const {task}=await post({action:'ai_account_task',request_id:last});if(task?.request_id===last)restored=recoveredDraft(task)}catch{}
   if(restored)result(j.status==='completed'?'success':'pending',restored);
  }
  // Only release the browser lock after the server confirms a stored final state.
  // A new request still requires new consent, ID and quota; never replay the old ID.
  if(j.status==='review'){const prior=heldReview?.id===last?heldReview.text+'\n\n':restored?restored+'\n\n':'';result('error',prior+'Yêu cầu '+last+' đã kết thúc nhưng chưa có kết quả hoàn chỉnh. Hạn mức cũ vẫn được giữ; có thể tạo yêu cầu mới sau khi xác nhận.');heldReview=null;remember(null);consent.checked=false;}
  else if(['completed','failed','paused'].includes(j.status)){remember(null);consent.checked=false;}
 }catch(e){result('error',(heldReview?.id===last?heldReview.text+'\n\n':'')+e.message+' · Yêu cầu '+last+'; có thể xác nhận gửi lượt mới.')}
 finally{busy=false;controls();if(refreshAfter)await status()}
}
check.addEventListener('click',()=>recover());
function invalidateConsent(){consent.checked=false;controls()}
modeControl.addEventListener('change',()=>{task.hidden=modeControl.value!=='task';$('live-save-wrap').hidden=task.hidden;if(task.hidden)$('live-save-history').checked=false;invalidateConsent()});
$('live-save-history').addEventListener('change',invalidateConsent);
task.addEventListener('input',invalidateConsent);
$('settings-form').addEventListener('input',invalidateConsent);
$('settings-form').addEventListener('change',invalidateConsent);
$('settings-form').addEventListener('office-vault-change',()=>{invalidateConsent();if($('settings-form').dataset.vaultBusy!=='1')status()});
$('people').addEventListener('click',e=>{if(!e.target.closest('button[data-index]'))return;task.value='';invalidateConsent();if(!busy&&!last)result('idle','Chưa chạy. Kết quả chỉ là bản nháp, cần duyệt.')});
consent.addEventListener('change',controls);
refresh.addEventListener('click',async()=>{await status();if(last)await recover(false)});
task.hidden=modeControl.value!=='task';$('live-save-wrap').hidden=task.hidden;
if(last)result('pending','Đang kiểm tra yêu cầu '+last+'; không tự gửi lại.');
controls();status().then(()=>{if(last&&(ready||testReady))return recover(false)});
