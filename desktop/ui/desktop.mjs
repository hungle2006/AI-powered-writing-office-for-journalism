import {validatePack,draft} from './evidence-review-core.mjs';
import {permitted,summarizeCSV} from './hybrid-core.mjs';
const $=id=>document.getElementById(id);
let facts=[],selected=new Set(),generation=0,paired=false,busy=false,timer=null;
function clear(){generation++;facts=[];selected.clear();$('file').value='';$('facts').replaceChildren();$('result').value='';$('draft').disabled=true;$('file-status').textContent='Chưa chọn tệp.'}
function invalidate(){$('result').value='';$('draft').disabled=!selected.size}
$('clear').addEventListener('click',clear);
$('file').addEventListener('change',async e=>{
 const file=e.target.files[0];clear();const gen=generation;if(!file)return;
 try{
  if(!permitted(file.name)||file.size>500000||!/\.(csv|json)$/i.test(file.name))throw Error('Tệp không được phép hoặc lớn hơn 500 KB');
  const bytes=await file.arrayBuffer();const text=new TextDecoder('utf-8',{fatal:true}).decode(bytes);if(gen!==generation)return;
  if(/\.csv$/i.test(file.name)){
   const stats=summarizeCSV(text),sha=await crypto.subtle.digest('SHA-256',bytes);if(gen!==generation)return;
   $('result').value='Thống kê mô tả cục bộ (số thực JavaScript; không phải Evidence Pack chuẩn).\nSHA256: '+Array.from(new Uint8Array(sha)).map(x=>x.toString(16).padStart(2,'0')).join('')+'\n'+JSON.stringify(stats,null,2);
   $('file-status').textContent='Đã đọc CSV. Không gửi dữ liệu.';return;
  }
  facts=validatePack(JSON.parse(text));
  for(const f of facts){const label=document.createElement('label'),cb=document.createElement('input'),span=document.createElement('span');cb.type='checkbox';span.textContent=f.value+' · '+f.source+' · '+f.location;cb.addEventListener('change',()=>{cb.checked?selected.add(f.id):selected.delete(f.id);invalidate()});label.append(cb,span);$('facts').append(label)}
  $('file-status').textContent='Chọn bằng chứng được phép sử dụng; SHA256 khai báo chưa được đối chiếu nguồn.';
 }catch(err){if(gen===generation)$('file-status').textContent=err.message}
});
$('draft').addEventListener('click',()=>{try{$('result').value=draft(facts,$('kind').value,$('topic').value.trim(),selected)}catch(e){$('file-status').textContent=e.message}});
for(const id of ['topic','kind'])$(id).addEventListener('input',()=>{if(facts.length)invalidate()});
const invoke=()=>window.__TAURI__?.core?.invoke;
function controls(){$('pair').disabled=busy||paired;$('heartbeat').disabled=busy||!paired;$('disconnect').disabled=busy||!paired;}
async function call(action){
 if(busy)return;
 if(action==='pair'&&(!$('consent').checked||!/^[A-Za-z0-9_-]{43}$/.test($('pair-code').value.trim()))){$('device-status').textContent='Cần mã hợp lệ và xác nhận quyền gửi trạng thái.';return}
 const run=invoke();if(!run){$('device-status').textContent='Chỉ hoạt động trong ứng dụng desktop.';return}
 busy=true;controls();
 const code=action==='pair'?$('pair-code').value.trim():null;$('pair-code').value='';
 try{const r=await run('device_request',{action,pairCode:code});paired=r.paired===true;$('device-status').textContent=paired?'Cloud đã xác nhận '+(r.last_seen?'heartbeat '+new Date(r.last_seen*1000).toLocaleString('vi-VN'):'ghép nối'):'Đã ngắt kết nối.';
 if(paired&&!timer)timer=setInterval(()=>{if(paired&&!busy)call('heartbeat')},60000)
 }catch(e){const msg=String(e);$('device-status').textContent=msg+' · Chưa xác nhận online.';if(action==='disconnect'||/HTTP 40[13]|chưa ghép nối|thu hồi/i.test(msg))paired=false}
 finally{if(!paired&&timer){clearInterval(timer);timer=null}busy=false;controls()}
}
window.addEventListener('pagehide',()=>{if(timer){clearInterval(timer);timer=null}});
$('pair').addEventListener('click',()=>call('pair'));$('heartbeat').addEventListener('click',()=>call('heartbeat'));$('disconnect').addEventListener('click',()=>call('disconnect'));controls();
