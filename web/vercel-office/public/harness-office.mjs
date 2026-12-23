import {latestByRole,stateLabel} from './harness-state.mjs?v=1';
import {hasCurrentClaim,isExecutionPhase,setOfficeMotion} from './office-harness-motion.mjs?v=1';
const list=document.getElementById('agents'),drawer=document.getElementById('team-drawer'),panel=document.getElementById('office-panel');
const section=document.createElement('section');section.className='office-task-panel';section.setAttribute('aria-label','Unified Harness');
const heading=document.createElement('div'),title=document.createElement('h3'),refresh=document.createElement('button'),status=document.createElement('p'),detail=document.createElement('p'),link=document.createElement('a');
title.textContent='Unified Harness';refresh.textContent='Đọc trạng thái';refresh.type='button';status.setAttribute('role','status');link.href='./harness.html';link.textContent='Kế hoạch và checkpoint →';
heading.className='replay-heading';title.className='drawer-section-title';heading.append(title,refresh);section.append(heading,status,detail,link);document.querySelector('.office-task-panel').after(section);
// The interaction panel is explicit simulation; real reports below contain
// only fields returned by the authenticated checkpoint endpoint.
const social=document.createElement('section');social.className='office-task-panel';social.setAttribute('aria-label','Trao đổi và báo cáo');
const socialHeading=document.createElement('h3');socialHeading.className='drawer-section-title';socialHeading.textContent='Trao đổi & báo cáo';
const targetLabel=document.createElement('label');targetLabel.textContent='Trao đổi với ';
const target=document.createElement('select');target.setAttribute('aria-label','Thành viên trao đổi');
const roleIds=['atlas','sofia','leo','oliver','mia','noah','eva','emma','kai','luna','hugo','iris'];
const name=id=>id[0].toUpperCase()+id.slice(1);
for(const id of roleIds){const option=document.createElement('option');option.value=id;option.textContent=name(id);target.append(option)}targetLabel.append(target);
const startChat=document.createElement('button'),stopChat=document.createElement('button'),speak=document.createElement('button'),socialStatus=document.createElement('p'),dialogue=document.createElement('p'),history=document.createElement('details'),summary=document.createElement('summary'),reportList=document.createElement('ol');
startChat.type=stopChat.type=speak.type='button';startChat.textContent='Mô phỏng trao đổi';stopChat.textContent='Dừng trao đổi';stopChat.disabled=true;speak.textContent='Nghe lời thoại mô phỏng';speak.disabled=true;
socialStatus.setAttribute('role','status');socialStatus.textContent='Chọn nhân vật và người trao đổi. Đây là mô phỏng, không gọi AI.';
dialogue.hidden=true;history.open=false;summary.textContent='Báo cáo checkpoint đã đọc (0)';history.append(summary,reportList);
social.append(socialHeading,targetLabel,startChat,stopChat,speak,socialStatus,dialogue,history);section.after(social);
let observed=new Map(),reports=[],spokenLines=null;
const cancelVoice=()=>{if(typeof speechSynthesis!=='undefined'&&spokenLines)speechSynthesis.cancel()};
function resetReports(){observed=new Map();reports=[];reportList.replaceChildren();summary.textContent='Báo cáo checkpoint đã đọc (0)';window.dispatchEvent(new Event('office-social-clear'));cancelVoice();spokenLines=null}
function updateReports(next,recordedAt){
 for(const [id,task] of Object.entries(next)){
  const key=JSON.stringify([task.task_id,task.state,task.timestamp]);if(observed.get(id)===key)continue;
  const changed=observed.has(id);observed.set(id,key);
  const label=displayState(task);
  const record={id,task,label,recordedAt};
  reports.unshift(record);if(reports.length>36)reports.pop();
  // A gesture denotes a newly observed state, not an acknowledgement from a model.
  if(changed)window.dispatchEvent(new CustomEvent('office-social-checkpoint',{detail:{id,state:task.state}}));
 }
 const items=reports.map(({id,task,label,recordedAt})=>{
  const li=document.createElement('li'),p=document.createElement('p'),a=document.createElement('a');
  p.textContent=name(id)+' · '+label+' · '+new Date(recordedAt*1000).toLocaleTimeString('vi-VN')+' — '+task.goal+' · '+(task.tool||task.model||'Model chưa xác minh')+' · '+(task.progress===1?'Đã có kết quả':'Chưa xác minh tỷ lệ hoàn thành')+' · Token: '+(task.usage?JSON.stringify(task.usage):'chưa xác minh')+(task.error_code?' · '+task.error_code:'');
  a.href='./harness.html?workflow='+encodeURIComponent(task.workflow_id);a.textContent='Xem lịch sử nhiệm vụ';li.append(p,a);return li
 });
 reportList.replaceChildren(...items);summary.textContent='Báo cáo checkpoint đã đọc ('+reports.length+')';
}
startChat.onclick=()=>{
 const from=list.querySelector('[aria-pressed="true"]')?.dataset.id;
 if(!from){socialStatus.textContent='Hãy chọn thành viên đã tải trong danh sách.';return}
 if(from===target.value){socialStatus.textContent='Chọn một thành viên khác để trao đổi.';return}
 cancelVoice();spokenLines=null;speak.disabled=true;dialogue.hidden=true;
 window.dispatchEvent(new CustomEvent('office-social-request',{detail:{from,to:target.value}}));
};
stopChat.onclick=()=>{window.dispatchEvent(new CustomEvent('office-social-request',{detail:{stop:true}}));cancelVoice()};
window.addEventListener('office-social-state',({detail:data})=>{
 socialStatus.textContent=data.text;startChat.disabled=data.phase!=='idle';stopChat.disabled=data.phase==='idle';
 if(data.lines){spokenLines=data.lines;dialogue.hidden=false;dialogue.textContent=data.lines.map((line,i)=>(i===data.turn?'▶ ':'')+name(line.id)+': '+line.text).join(' | ');speak.disabled=false}
 if(data.phase==='idle')cancelVoice();
});
speak.onclick=()=>{
 // Never send task goals, draft text or checkpoint data to a speech service.
 if(!spokenLines||typeof speechSynthesis==='undefined'||typeof SpeechSynthesisUtterance==='undefined'){socialStatus.textContent='Thiết bị chưa hỗ trợ đọc lời thoại; xem nội dung bên dưới.';return}
 const voice=speechSynthesis.getVoices().find(v=>v.localService&&v.lang.toLowerCase().startsWith('vi'));
 if(!voice){socialStatus.textContent='Chưa có giọng tiếng Việt cục bộ. Lời thoại vẫn được hiển thị bằng chữ.';return}
 speechSynthesis.cancel();for(const line of spokenLines){const utterance=new SpeechSynthesisUtterance(name(line.id)+': '+line.text);utterance.voice=voice;utterance.lang=voice.lang;speechSynthesis.speak(utterance)}
};
const initial='Chưa đọc checkpoint.';
status.textContent=initial;
let rows=null,asOf=0,pending=null,clock=null,generation=0,claimReads=0,followup=false;
const visible=()=>!document.hidden&&!panel.hidden&&document.body.dataset.v24View!=='dashboard';
const displayState=t=>isExecutionPhase(t.state)&&!hasCurrentClaim(t,asOf)?'Chưa xác minh kết quả · dấu hiệu thực thi đã hết hạn':stateLabel(t.state);
function paint(){
 for(const button of list.children){
  const t=drawer.hidden?null:rows?.[button.dataset.id];let badge=button.querySelector('.harness-role-status');
  if(!t){badge?.remove();delete button.dataset.harnessState;continue}
  if(!badge){badge=document.createElement('span');badge.className='harness-role-status';(button.querySelector('.name')?.parentElement||button).append(badge)}
  badge.textContent=displayState(t);button.dataset.harnessState=isExecutionPhase(t.state)&&!hasCurrentClaim(t,asOf)?'unconfirmed':t.state;
 }
 selected();
}
function selected(){
 const id=list.querySelector('[aria-pressed="true"]')?.dataset.id,t=drawer.hidden?null:rows?.[id];
 link.href=t?'./harness.html?workflow='+encodeURIComponent(t.workflow_id):'./harness.html';
 link.textContent=t?'Kết quả và lịch sử của nhiệm vụ →':'Kế hoạch và checkpoint →';
 detail.textContent=t?`${id} · ${displayState(t)} · ${t.tool||t.model||'Model chưa xác minh'} · ${t.goal} · Tiến độ: ${t.progress===1?'đã có kết quả':'chưa có tỷ lệ đã xác minh'} · Token: ${t.usage?JSON.stringify(t.usage):'chưa xác minh'} · ${t.error_code||'Không có lỗi đã ghi nhận'}${t.state==='waiting_approval'?' · Cần đọc và xác nhận dữ liệu':''}`:
 'Đọc checkpoint D1 để theo dõi cử chỉ. Chuyển động nền và phát lại chỉ là mô phỏng.';
}
function clear(){
 generation++;clearTimeout(clock);claimReads=0;followup=false;
 pending?.abort();pending=null;refresh.disabled=false;
 rows=null;asOf=0;setOfficeMotion(null);resetReports();status.textContent=initial;paint();
}
async function load(){
 if(!visible())return;
 if(pending){followup=true;return}
 clearTimeout(clock);
 const ticket=generation,controller=new AbortController();pending=controller;refresh.disabled=true;
 const timeout=setTimeout(()=>controller.abort(),12000);
 if(!rows&&!drawer.hidden)status.textContent='Đang đọc checkpoint…';
 try{
  const r=await fetch('/api/cloud',{method:'POST',credentials:'same-origin',cache:'no-store',signal:controller.signal,headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'ai_account_harness_overview'})});
  if(!r.ok)throw Error(r.status===401?'Đăng nhập Cloud để đọc trạng thái.':'Chưa đọc được Harness; mở trung tâm để kiểm tra.');
  const data=await r.json(),next=latestByRole(data);if(!next)throw Error('Checkpoint chưa hợp lệ.');
  if(ticket!==generation||!visible())return;
  rows=drawer.hidden?null:next;asOf=data.as_of;setOfficeMotion(next,asOf);updateReports(next,asOf);
  status.textContent='Checkpoint lúc '+new Date(asOf*1000).toLocaleTimeString('vi-VN');paint();
  const reading=Object.values(next).some(t=>hasCurrentClaim(t,asOf));
  if(claimReads>0)claimReads--;
  if(reading||claimReads>0)clock=setTimeout(load,reading?5000:2500);
 }catch(e){
  if(ticket!==generation)return;
  claimReads=0;rows=null;asOf=0;setOfficeMotion(null);resetReports();status.textContent=e.name==='AbortError'?'Hết thời gian đọc checkpoint. Bạn có thể làm mới.':e.message;paint();
 }finally{
  clearTimeout(timeout);
  if(ticket===generation){pending=null;refresh.disabled=false;if(followup){followup=false;queueMicrotask(load)}}
 }
}
refresh.onclick=load;
new MutationObserver(paint).observe(list,{childList:true});
new MutationObserver(selected).observe(list,{subtree:true,attributes:true,attributeFilter:['aria-pressed']});
new MutationObserver(()=>{if(drawer.hidden)rows=null;paint()}).observe(drawer,{attributes:true,attributeFilter:['hidden']});
function guard(){if(!visible())clear()}
new MutationObserver(guard).observe(panel,{attributes:true,attributeFilter:['hidden']});
new MutationObserver(guard).observe(document.body,{attributes:true,attributeFilter:['data-v24-view']});
document.addEventListener('visibilitychange',guard);
if(typeof BroadcastChannel==='function'){
 let channel;
 const open=()=>{
  channel=new BroadcastChannel('office-harness');
  channel.onmessage=({data})=>{
   if(!visible()||!['changed','execution-requested'].includes(data?.type))return;
   // A hint grants no authority or visual state. Only the authenticated D1 read can do that.
   if(data.type==='execution-requested')claimReads=4;
   load();
  };
 };
 open();window.addEventListener('pageshow',event=>{if(event.persisted)open()});
 window.addEventListener('pagehide',()=>channel.close());
}
window.addEventListener('pagehide',clear);
