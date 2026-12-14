import {stateLabel} from './harness-state.mjs?v=background-pilot-1';
const $=id=>document.getElementById(id);
const el=(tag,text,cls)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n;};
let snapshot=null,selected='atlas',loading=false,experience=null,experienceEpoch=0;
function clearExperience(){experience=null;experienceEpoch++;$('experience').hidden=true;$('experience-preview').textContent='';$('experience-consent').checked=false;$('experience-save').disabled=true;}
async function api(body){const r=await fetch('/api/cloud',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const d=await r.json();if(!r.ok){if([401,403].includes(r.status)){clear();$('auth').hidden=false;$('status').textContent=d.error||'Cần đăng nhập';}throw Error(d.error||'Không đọc được dữ liệu');}return d;}
async function prepareExperience(t){clearExperience();const epoch=experienceEpoch;const owner=snapshot.owner_id;$('experience').hidden=false;$('experience-status').textContent='Đang xác minh checkpoint; chưa lưu.';try{const receipt=await api({action:'ai_account_harness_experience_preview',workflow_id:t.workflow_id,task_id:t.task_id});if(epoch!==experienceEpoch||snapshot?.owner_id!==owner)return;experience={receipt,owner,workflow_id:t.workflow_id,task_id:t.task_id};$('experience-preview').textContent=JSON.stringify(receipt,null,2);$('experience-status').textContent='Chưa lưu. Chỉ bản ghi bên dưới được lưu sau khi xác nhận.';}catch(e){if(epoch===experienceEpoch)$('experience-status').textContent=e.message;}}
$('experience-consent').onchange=()=>{$('experience-save').disabled=!experience||!$('experience-consent').checked;};
$('experience-save').onclick=async()=>{if(!experience||!$('experience-consent').checked)return;const chosen=experience,epoch=experienceEpoch;$('experience-save').disabled=true;$('experience-consent').checked=false;try{const saved=await api({action:'ai_account_harness_experience_save',workflow_id:chosen.workflow_id,task_id:chosen.task_id,record_sha256:chosen.receipt.record_sha256,expected_owner:chosen.owner,consent:true});if(epoch!==experienceEpoch)return;$('experience-status').textContent=(saved.deduplicated?'Đã có bản ghi này; không tạo trùng.':'Đã lưu trong bộ nhớ đúng nhân sự và dự án.')+' Memory ID: '+saved.memory_id+' · Chọn ID này trong memory_ids của Harness để tái sử dụng.';experience=null;}catch(e){if(epoch===experienceEpoch)$('experience-status').textContent=e.message;}};
const date=new Intl.DateTimeFormat('vi-VN',{dateStyle:'short',timeStyle:'short'});
function clear(){clearExperience();snapshot=null;$('workspace').hidden=true;$('roster').replaceChildren();$('profile').replaceChildren();$('tasks').replaceChildren();$('metrics').replaceChildren();}
function fact(list,label,value){list.append(el('dt',label),el('dd',value));}
function renderRoster(){
 const query=$('filter').value.trim().toLocaleLowerCase();$('roster').replaceChildren();
 for(const p of snapshot.profiles.filter(p=>(p.name+' '+p.role).toLocaleLowerCase().includes(query))){
  const b=el('button');b.type='button';b.setAttribute('aria-pressed',String(selected===p.agent_id));
  b.append(el('strong',p.name),el('small',p.role));b.onclick=()=>{selected=p.agent_id;render();$('agent-name').focus();};$('roster').append(b);
 }
 if(!$('roster').children.length)$('roster').append(el('p','Không có nhân sự phù hợp.'));
}
function render(){
 clearExperience();
 const p=snapshot.profiles.find(p=>p.agent_id===selected);if(!p)return;
 renderRoster();$('agent-name').textContent=p.name;$('agent-role').textContent=p.role;$('profile').replaceChildren();
 const instructions=el('section',undefined,'panel');instructions.append(el('h3','Trách nhiệm và hướng dẫn'));
 instructions.append(el('p',p.responsibility));
 const policy=el('dl',undefined,'facts');
 fact(policy,'Bộ nhớ','Chỉ dự án hiện tại, đúng nhân sự và phiên; chọn rõ memory_ids trước khi gửi.');
 fact(policy,'Ngữ cảnh',p.context_policy.focus);
 fact(policy,'Ngân sách',p.resource_budget.workflow_tasks_max+' bước / workflow · tối đa '+p.resource_budget.parallel_max+' bước song song · checkpoint '+p.resource_budget.checkpoint_bytes_max+' byte.');
 fact(policy,'Model','Hạn mức từ token_policy và kết nối Free Only được duyệt trên máy chủ.');
 fact(policy,'Thực thi mã','Terminal và mã tùy ý bị khóa.');
 fact(policy,'Đánh giá','Checkpoint hoàn thành chưa chứng minh dữ liệu đúng; bản nháp cần duyệt.');
 instructions.append(policy);$('profile').append(instructions);
 const tools=el('section',undefined,'panel');tools.append(el('h3','Quyền công cụ do máy chủ xác minh'));
 for(const id of p.tool_permissions){const t=snapshot.tools.find(t=>t.tool_id===id);tools.append(el('span',id+' · '+(t?.available?'đã cấu hình':'chưa bật'),'tool'));}
 tools.append(el('p','Đã cấu hình không đồng nghĩa gọi nguồn thành công. Mỗi lần thực thi vẫn kiểm tra quyền, phê duyệt và hạn mức.'));$('profile').append(tools);
 const rows=snapshot.tasks.filter(t=>t.agent_id===selected&&(!$('state').value||t.state===$('state').value));$('tasks').replaceChildren();
 for(const t of rows){
  const row=el('article',undefined,'task');row.append(el('h4',t.goal),el('p',t.task_id+' · '+stateLabel(t.state)),el('small','Workflow '+t.workflow_id+' · phiên bản '+t.version));
  if(t.error_code)row.append(el('p','Chẩn đoán: '+t.error_code));
  const usage=t.usage;if(usage){const parts=[];for(const key of ['prompt_tokens','completion_tokens','total_tokens'])if(Number.isFinite(usage[key]))parts.push(key+': '+usage[key]);row.append(el('p',parts.length?parts.join(' · '):'Chưa có số token được ghi nhận.'));}else row.append(el('p','Chưa có số token được ghi nhận.'));
  if(['completed','failed','retryable_error'].includes(t.state)){const b=el('button','Đề xuất kinh nghiệm từ checkpoint');b.type='button';b.onclick=()=>prepareExperience(t);row.append(b);}
  $('tasks').append(row);
 }
 if(!rows.length)$('tasks').append(el('p','Chưa có công việc phù hợp trong phạm vi lịch sử này.'));
}
async function load(){
 if(loading)return;loading=true;$('refresh').disabled=true;$('auth').hidden=true;clear();$('status').textContent='Đang đọc hồ sơ và checkpoint từ máy chủ…';
 try{
  const res=await fetch('/api/cloud',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'ai_account_harness_intelligence'})});
  const data=await res.json();if(!res.ok){if([401,403].includes(res.status))$('auth').hidden=false;throw Error(data.error||'Không đọc được dữ liệu.');}
  if(data.schema!=='office.agent-intelligence.v1'||data.profiles?.length!==12||!Array.isArray(data.tasks))throw Error('Dữ liệu workspace không hợp lệ.');
  snapshot=data;for(const [label,value] of [['Nhân sự',data.profiles.length],['Bước đã lưu trong phạm vi',data.tasks.length],['Kỹ năng đang hoạt động','Chưa triển khai']]){const m=el('div',undefined,'metric');m.append(el('span',label),el('strong',String(value)));$('metrics').append(m);}
  render();$('workspace').hidden=false;$('status').textContent='Đã đọc D1 · '+date.format(new Date(data.as_of*1000))+' · tối đa 100 bước gần nhất · không gọi AI';
 }catch(e){clear();$('status').textContent=e.message||'Không kết nối được.';}finally{loading=false;$('refresh').disabled=false;}
}
$('filter').oninput=()=>{if(snapshot)renderRoster();};$('state').onchange=()=>{if(snapshot)render();};$('refresh').onclick=load;
// No polling, background jobs, local copies of private data or automatic execution.
window.addEventListener('pagehide',clear);
window.addEventListener('pageshow',event=>{if(event.persisted)load();});
load();
