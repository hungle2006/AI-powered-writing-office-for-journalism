// Same-origin /api/cloud; session is scoped to that route. Never persist credentials or prompts.
const $=id=>document.getElementById(id);
const out=$('live-result'),go=$('live-run'),task=$('live-task'),consent=$('live-consent'),check=$('live-check');
let ready=false,last=null,busy=false;
async function post(data){
 const r=await fetch('./api/cloud',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 const j=await r.json();if(!r.ok)throw Error(j.error||'Cloud chưa sẵn sàng');return j;
}
function controls(){go.disabled=!ready||busy||!!last;check.disabled=!last||busy;}
async function status(){
 ready=false;controls();
 try{const j=await post({action:'ai_account_status'});ready=j.enabled===true;$('live-health').textContent=ready?'Đã xác thực · Free Only · '+j.quota.own+'/'+j.quota.ownCap+' lượt đã giữ trong 24 giờ':(j.reason||'AI chưa được bật.')}
 catch(e){$('live-health').textContent=e.message+' — kiểm tra đăng nhập Cloud và cấu hình.'}
 controls();
}
function slot(name){return Object.fromEntries(['provider','model','connection'].map(f=>[f,$(name+'-'+f).value.trim()]))}
go.addEventListener('click',async()=>{
 if(!ready||busy||last)return;
 if(!consent.checked||!$('free').checked){out.textContent='Cần xác nhận gửi dữ liệu và bật Free Only.';return}
 const mode=$('live-mode').value;
 if(mode==='task'&&!task.value.trim()){out.textContent='Nhập nhiệm vụ.';return}
 const payload={role:$('person-name').textContent.trim().toLowerCase(),mode,primary:slot('primary'),fallback:slot('fallback'),auto:$('auto').checked,free:true,consent:true,task:mode==='task'?task.value:''};
 last=crypto.randomUUID();busy=true;controls();out.textContent='Đang gửi yêu cầu có giới hạn…';
 try{
  const j=await post({action:'ai_account_run',request_id:last,payload});
  out.textContent=j.status==='completed'?'API thật · '+j.provider+' · '+j.model+'\n\n'+j.text:(j.message||j.status||'Không hoàn tất');
  if(['completed','failed','paused'].includes(j.status))last=null;
  else out.textContent+='\nYêu cầu '+last+' cần kiểm tra; không tự gửi lại.';
 }catch(e){out.textContent=e.message+'\nYêu cầu '+last+' chưa xác định. Kiểm tra trạng thái, không gửi lại.'}
 finally{busy=false;consent.checked=false;await status()}
});
check.addEventListener('click',async()=>{
 if(!last||busy)return;
 busy=true;controls();
 try{const j=await post({action:'ai_account_get',request_id:last});out.textContent='Yêu cầu '+last+' · '+j.status+(j.status==='completed'?' — đã ghi nhận hoàn tất; nội dung không lưu trên ledger.':' — không tự gửi lại.');
  if(['completed','failed','paused'].includes(j.status))last=null;
 }catch(e){out.textContent=e.message}
 finally{busy=false;controls()}
});
$('live-mode').addEventListener('change',()=>{task.hidden=$('live-mode').value!=='task'});
$('live-refresh').addEventListener('click',()=>{if(!busy)status()});
status();
