const $=id=>document.getElementById(id);let busy=false,clearTimer;
async function post(action,args={}){
 const r=await fetch('./api/cloud',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,...args})});let j;try{j=await r.json();if(!j||typeof j!=='object'||Array.isArray(j))throw Error('Invalid response')}catch{throw Error('Máy chủ chưa trả dữ liệu hợp lệ')}if(!r.ok)throw Error(j.error||'Cloud chưa sẵn sàng');return j;
}
function clearCode(){clearTimeout(clearTimer);$('pair-code').value=''}
function controls(){for(const id of ['device-create','device-refresh'])$(id).disabled=busy;for(const btn of $('device-list').querySelectorAll('.device-card button'))btn.disabled=busy||btn.dataset.revoked==='true'}
async function list(){
 const j=await post('device_list'),out=$('device-list');out.replaceChildren();
 for(const d of j.devices||[]){const box=document.createElement('div'),title=document.createElement('strong'),p=document.createElement('p'),btn=document.createElement('button');box.className='device-card';title.textContent=d.label;p.textContent=d.state==='revoked'?'Đã thu hồi':d.expired?'Hết hạn':d.state==='pending'?'Chờ ghép nối':d.online?'Online · '+d.activity:'Offline';btn.textContent='Thu hồi';btn.type='button';btn.dataset.revoked=String(d.state==='revoked');btn.disabled=busy||d.state==='revoked';btn.addEventListener('click',()=>work(async()=>{if(!confirm('Thu hồi quyền của thiết bị này?'))return;await post('device_revoke',{id:d.id});await list()}));box.append(title,p,btn);out.append(box)}
 if(!out.children.length){const empty=document.createElement('p');empty.textContent='Chưa có thiết bị ghép nối.';out.append(empty)}
 $('device-status').textContent='Đã xác thực tài khoản Cloud. '+(j.devices||[]).length+' thiết bị.';
}
async function work(fn){if(busy)return;busy=true;controls();try{await fn()}catch(e){$('device-status').textContent=e.message+' — kiểm tra đăng nhập Cloud hoặc cấu hình backend.'}finally{busy=false;controls()}}
$('device-create').addEventListener('click',()=>work(async()=>{clearCode();const j=await post('device_begin',{label:$('device-label').value});$('pair-code').value=j.pair_code;clearTimer=setTimeout(clearCode,600000);await list()}));
$('device-refresh').addEventListener('click',()=>work(list));$('pair-clear').addEventListener('click',clearCode);window.addEventListener('pagehide',clearCode);work(list);
