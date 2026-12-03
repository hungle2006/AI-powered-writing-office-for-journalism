
const $=id=>document.getElementById(id);
const labels={queued:'Chờ thực thi',running:'Đang tạo nội dung',completed:'Đã có kết quả AI',failed:'Thất bại',interrupted:'Gián đoạn'};
let selected=null,providers={},busy=false,timer=null,authenticated=false,output='',pending=null,active=false,used=0,limit=5;
const pane=name=>{ $('agent-workspace').dataset.pane=name;document.querySelectorAll('.agent-pane-nav button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.pane===name)));if(matchMedia('(max-width:800px)').matches)document.querySelector('.agent-shell').scrollTop=0 };
document.querySelectorAll('.agent-pane-nav button').forEach(b=>b.onclick=()=>pane(b.dataset.pane));
const count=()=>{$('counter').textContent=$('prompt').value.length+' / 4000'};$('prompt').addEventListener('input',count);
const status=s=>$('agent-status').textContent=s;
async function api(action,data={}){
 const response=await fetch('/api/cloud',{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,...data})});
 const result=await response.json();if(!response.ok){const e=new Error(result.error||'Không kết nối được');e.status=response.status;throw e}return result;
}
function updateControls(){
 const p=$('provider').value,ready=p==='openai'?providers.openai:providers.workers_ai;
 $('submit-task').disabled=busy||!authenticated||!ready||active||used>=limit;
 $('submit-task').textContent=busy?'Đang gửi…':active?'Đang có nhiệm vụ hoạt động':used>=limit?'Đã hết lượt hôm nay':'Giao nhiệm vụ';
 $('provider').querySelector('[value="openai"]').disabled=!providers.openai;
 $('provider').querySelector('[value="workers-ai"]').disabled=!providers.workers_ai;
 $('provider-note').textContent=ready?'Nhà cung cấp đã được cấu hình.':'Nhà cung cấp chưa được cấu hình.';
}
function deny(e){if(e.status===401){authenticated=false;document.body.dataset.agentAuth='required';$('agent-auth').hidden=false;$('agent-workspace').hidden=true;$('refresh').hidden=true;clearTimeout(timer);status('Cần đăng nhập Google.')}else {status(e.message);$('refresh').hidden=false}updateControls()}
async function details(id){
 const {task,events}=await api('agent_get',{id});if(selected!==id)return;
 $('task-state').textContent=(labels[task.state]||task.state)+' · '+task.model;
 output=task.output||'';$('task-output').textContent=output||task.error||task.prompt;$('task-output').hidden=false;$('result-empty').hidden=true;
 $('copy').disabled=!output;$('events').replaceChildren(...events.map(e=>{const li=document.createElement('li');li.textContent=(labels[e.state]||e.state)+' · '+new Date(e.created_at*1000).toLocaleString('vi-VN');return li}));
}
async function refresh(){
 clearTimeout(timer);
 try{
  const data=await api('agent_list');providers=data.providers;authenticated=true;document.body.dataset.agentAuth='ready';used=data.used;limit=data.limit;active=data.tasks.some(t=>['queued','running'].includes(t.state));$('agent-auth').hidden=true;$('agent-workspace').hidden=false;$('refresh').hidden=false;status('Đã kết nối · Điều phối văn bản trên Cloud');$('quota').textContent=data.used+' / '+data.limit+' nhiệm vụ hôm nay (UTC)';
  const list=$('task-list');list.replaceChildren();
  if(!data.tasks.length){const p=document.createElement('p');p.className='agent-muted';p.textContent='Chưa có nhiệm vụ.';list.append(p)}
  if(!selected&&data.tasks.length)selected=data.tasks[0].id;
  for(const t of data.tasks){const b=document.createElement('button'),strong=document.createElement('strong'),small=document.createElement('small');b.type='button';b.setAttribute('aria-current',String(selected===t.id));strong.textContent=t.prompt.slice(0,100);small.textContent=labels[t.state]||t.state;b.append(strong,small);b.onclick=()=>{selected=t.id;pane('result');refresh()};list.append(b)}
  if(selected)await details(selected);
  if(data.tasks.some(t=>['queued','running'].includes(t.state)))timer=setTimeout(refresh,3000);
 }catch(e){deny(e)}finally{updateControls()}
}
$('provider').onchange=updateControls;
$('refresh').onclick=refresh;
$('copy').onclick=async()=>{if(output)try{await navigator.clipboard.writeText(output);status('Đã sao chép kết quả.')}catch{status('Không thể sao chép tự động; hãy chọn văn bản.')}};
$('task-form').onsubmit=async e=>{
 e.preventDefault();if(busy||!authenticated)return;
 const prompt=$('prompt').value.trim(),provider=$('provider').value;
 if(!prompt)return;
 if(!pending||pending.prompt!==prompt||pending.provider!==provider)pending={id:crypto.randomUUID(),prompt,provider,environment:'cloud'};
 busy=true;updateControls();
 try{const r=await api('agent_create',pending);selected=r.id;pending=null;$('prompt').value='';count();pane('result');await refresh()}
 catch(e){deny(e);if(e.status===409||e.status===429||e.status===400)pending=null}
 finally{busy=false;updateControls()}
};
refresh();
