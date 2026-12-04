const $=id=>document.getElementById(id);
const out=$('live-result'),go=$('live-run'),token=$('live-token'),task=$('live-task'),consent=$('live-consent'),health=$('live-health'),recheck=$('live-recheck'),modeControl=$('live-mode');
let ready=false,busy=false,checking=false;
function controls(){go.disabled=!ready||busy||checking;recheck.disabled=busy||checking;}
function result(state,message){out.dataset.state=state;out.textContent=message;}
function setHealth(state,message){health.dataset.state=state;health.textContent=message;}
async function status(){
 if(busy||checking)return;
 checking=true;ready=false;controls();setHealth('pending','Đang kiểm tra máy chủ…');
 try{
  const r=await fetch('./api/ai-live',{cache:'no-store'}),j=await r.json();
  if(!r.ok||j.mode!=='restricted'||j.freeOnly!==true||typeof j.enabled!=='boolean')throw Error('invalid status');
  ready=j.enabled===true;
  setHealth(ready?'ready':'locked',ready?'Đã bật truy cập riêng. Vẫn cần kết nối được duyệt.':'API đang khóa. Quản trị viên cần cấu hình mã truy cập trên Vercel.');
 }catch{setHealth('error','Không kiểm tra được máy chủ. Hãy kiểm tra lại.')}
 finally{checking=false;controls();}
}
function slot(name){return Object.fromEntries(['provider','model','connection'].map(f=>[f,$(name+'-'+f).value.trim()]))}
go.addEventListener('click',async()=>{
 if(!ready||busy||checking)return;
 if(!consent.checked||!token.value){result('error','Nhập mã truy cập riêng và xác nhận gửi dữ liệu.');return}
 if(!$('free').checked){result('error','Bản này chỉ hỗ trợ Free Only.');return}
 const mode=modeControl.value;
 if(mode==='task'&&!task.value.trim()){result('error','Nhập nhiệm vụ.');return}
 const role=$('person-name').textContent.trim();
 const payload={role:role.toLowerCase(),mode,primary:slot('primary'),fallback:slot('fallback'),auto:$('auto').checked,free:true,consent:true,task:mode==='task'?task.value:''};
 const secret=token.value;token.value='';consent.checked=false;busy=true;controls();result('pending','Đang gửi yêu cầu của '+role+'…');
 try{
  const r=await fetch('./api/ai-live',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json','Authorization':'Bearer '+secret},body:JSON.stringify(payload)});const j=await r.json();
  if(r.ok&&j.status==='completed')result('success',role+' · API thật · '+j.provider+' · '+j.model+' · '+(j.slot==='primary'?'Chính':'Dự phòng')+'\n\n'+j.text+'\n\nBản nháp · cần người dùng duyệt.');
  else result('error',role+' · '+(j.error||j.message||'Không hoàn tất')+'\n'+(Array.isArray(j.attempts)?j.attempts:[]).map(x=>x.slot+': '+x.status+(x.code?' ('+x.code+')':'')).join('\n'));
 }catch{result('error','Không kết nối được máy chủ. Không tự gửi lại.')}
 finally{busy=false;controls();}
});
function updateMode(){task.hidden=modeControl.value!=='task'}
modeControl.addEventListener('change',()=>{updateMode();consent.checked=false});
recheck.addEventListener('click',status);recheck.hidden=false;
$('people').addEventListener('click',e=>{if(!e.target.closest('button[data-index]'))return;token.value='';consent.checked=false;task.value='';if(!busy)result('idle','Chưa chạy. Kết quả chỉ là bản nháp, cần duyệt.')});
updateMode();controls();status();
