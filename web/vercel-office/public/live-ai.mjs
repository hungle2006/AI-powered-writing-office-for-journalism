const $=id=>document.getElementById(id);
const out=$('live-result'),go=$('live-run'),token=$('live-token'),task=$('live-task'),consent=$('live-consent');
async function status(){try{const r=await fetch('./api/ai-live',{cache:'no-store'}),j=await r.json();$('live-health').textContent=j.enabled?'Máy chủ đã bật chế độ truy cập riêng; cần kết nối được duyệt.':'Chưa thiết lập mã truy cập trên Vercel. API đang khóa.'}catch{$('live-health').textContent='Không kiểm tra được máy chủ.'}}
function slot(name){return Object.fromEntries(['provider','model','connection'].map(f=>[f,$(name+'-'+f).value.trim()]))}
go.addEventListener('click',async()=>{
 if(!consent.checked||!token.value){out.textContent='Nhập mã truy cập riêng và xác nhận gửi dữ liệu.';return}
 if(!$('free').checked){out.textContent='Bản này chỉ hỗ trợ Free Only.';return}
 const mode=$('live-mode').value;
 if(mode==='task'&&!task.value.trim()){out.textContent='Nhập nhiệm vụ.';return}
 const payload={role:$('person-name').textContent.trim().toLowerCase(),mode,primary:slot('primary'),fallback:slot('fallback'),auto:$('auto').checked,free:true,consent:true,task:mode==='task'?task.value:''};
 const secret=token.value;token.value='';go.disabled=true;out.textContent='Đang gửi yêu cầu có giới hạn…';
 try{const r=await fetch('./api/ai-live',{method:'POST',headers:{'Content-Type':'application/json','Authorization':'Bearer '+secret},body:JSON.stringify(payload)});const j=await r.json();out.textContent=j.status==='completed'?'API thật · '+j.provider+' · '+j.model+' · '+(j.slot==='primary'?'Chính':'Dự phòng')+'\n\n'+j.text:(j.error||j.message||'Không hoàn tất')+'\n'+(j.attempts||[]).map(x=>x.slot+': '+x.status+(x.code?' ('+x.code+')':'')).join('\n')}
 catch{out.textContent='Không kết nối được máy chủ. Không tự gửi lại.'}finally{go.disabled=false}
});
$('live-mode').addEventListener('change',()=>{task.hidden=$('live-mode').value!=='task'});
status();
