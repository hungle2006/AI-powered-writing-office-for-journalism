import {createDraftPersistence} from './editor-storage.mjs?v=1';
const $=id=>document.getElementById(id);
const STORAGE_KEY='ai-office-projects-v018';
let projects=[],selectedId=null,busy=false;
try{projects=JSON.parse(localStorage.getItem(STORAGE_KEY)||'[]');if(!Array.isArray(projects))projects=[]}catch{}
const active=()=>projects.find(p=>p.id===selectedId);
const newProject=()=>({id:crypto.randomUUID(),topic:'',kind:'journalism',sources:[{title:'',url:'',text:''}],draft:'',notes:[],checks:[],status:'draft',updated:Date.now()});
function write(){
 try{localStorage.setItem(STORAGE_KEY,JSON.stringify(projects));$('project-indicator').textContent='Đã lưu trên trình duyệt';window.dispatchEvent(new Event('office-projects-saved'))}
 catch{$('project-indicator').textContent='Không lưu được: bộ nhớ đầy'}
}
const persistence=createDraftPersistence(write);
window.addEventListener('pagehide',()=>persistence.flush());
document.addEventListener('visibilitychange',()=>{if(document.hidden)persistence.flush()});
$('writing-panel').addEventListener('focusout',()=>persistence.flush());
const entries=new Map();
function projectTitle(p){return p.topic||'Bản thảo chưa đặt tên'}
function renderProjects(){
 const frag=document.createDocumentFragment();entries.clear();
 for(const p of projects){
  const button=document.createElement('button');button.className='project-entry';button.textContent=projectTitle(p);button.disabled=busy;button.setAttribute('aria-pressed',String(p.id===selectedId));
  button.onclick=()=>{readFields();persistence.save();selectedId=p.id;showProject()};entries.set(p.id,button);frag.append(button);
 }
 $('project-list').replaceChildren(frag);
}
function readFields(){
 const p=active();if(!p)return;
 p.topic=$('topic').value;p.kind=$('kind').value;p.draft=$('draft').value;p.updated=Date.now();
 const title=projectTitle(p),button=entries.get(p.id);if(button&&button.textContent!==title)button.textContent=title;
 if($('editor-title').textContent!==(p.topic||'Bản thảo mới'))$('editor-title').textContent=p.topic||'Bản thảo mới';
}
function renderReview(){
 const p=active(),status=p.status;
 const label=({approved:'Đã duyệt trên thiết bị này',rejected:'Yêu cầu chỉnh sửa',awaiting_approval:'Chờ người dùng duyệt',manual_review:'Cần kiểm tra thủ công'})[status]||'Chưa duyệt';
 if($('review-status').textContent!==label)$('review-status').textContent=label;
 $('approve-draft').disabled=busy||status!=='awaiting_approval';$('reject-draft').disabled=busy||status!=='awaiting_approval';$('export-draft').disabled=busy||status!=='approved';
}
function renderEvents(){
 const p=active(),frag=document.createDocumentFragment();
 for(const note of p.notes||[]){const el=document.createElement('div');el.className='event';el.textContent=note.agent.toUpperCase()+' · '+note.message;frag.append(el)}
 $('editor-events').replaceChildren(frag);window.officeReplayNotes=p.notes||[];
 window.dispatchEvent(new CustomEvent('office-workflow',{detail:window.officeReplayNotes}));$('view-replay').disabled=window.officeReplayNotes.length!==12;
}
function invalidateReview(){
 const p=active();
 if(p.status==='draft'&&!(p.notes||[]).length&&!(p.checks||[]).length)return;
 p.status='draft';p.notes=[];p.checks=[];renderReview();renderEvents();
}
function changed(){readFields();invalidateReview();persistence.mark()}
function renderSources(){
 const p=active(),frag=document.createDocumentFragment();
 p.sources.forEach((source,index)=>{
  const card=document.createElement('div');card.className='source-card';
  for(const [key,label,limit] of [['title','Tên nguồn',180],['url','URL (tùy chọn)',1500],['text','Nội dung tài liệu (ít nhất 20 ký tự)',10000]]){
   const field=document.createElement(key==='text'?'textarea':'input');field.placeholder=label;field.setAttribute('aria-label',label+' '+(index+1));field.maxLength=limit;if(key==='text')field.rows=4;field.value=source[key]||'';field.disabled=busy;
   field.oninput=()=>{source[key]=field.value;changed()};card.append(field);
  }
  const remove=document.createElement('button');remove.textContent='Xóa nguồn';remove.disabled=busy||p.sources.length===1;
  remove.onclick=()=>{p.sources.splice(index,1);invalidateReview();persistence.save();renderSources()};card.append(remove);frag.append(card);
 });$('source-list').replaceChildren(frag);
}
function showProject(){
 if(!active()){const p=newProject();projects.unshift(p);selectedId=p.id;persistence.save()}
 const p=active();$('topic').value=p.topic;$('kind').value=p.kind;$('draft').value=p.draft;$('editor-title').textContent=p.topic||'Bản thảo mới';$('editor-status').textContent='Xử lý theo quy tắc · không kiểm chứng độc lập';
 renderSources();renderProjects();renderEvents();renderReview();
}
function setBusy(value){
 busy=value;for(const id of ['topic','kind','draft','add-source','new-project','delete-project','editor-run'])$(id).disabled=value;
 renderSources();for(const button of entries.values())button.disabled=value;renderReview();
}
function switchView(writing,dashboard=false){
 const office=$('office-panel'),editor=$('writing-panel'),overview=$('dashboard-tab');
 const wasDashboard=document.body.dataset.v24View==='dashboard';
 const unchanged=editor.hidden===!writing&&office.hidden===writing&&wasDashboard===dashboard;
 if(unchanged)return;
 // Set final view once. The overview never briefly wakes the 3D renderer.
 if(dashboard)document.body.dataset.v24View='dashboard';else delete document.body.dataset.v24View;
 office.hidden=writing;editor.hidden=!writing;
 $('office-tab').setAttribute('aria-pressed',String(!writing&&!dashboard));
 $('writing-tab').setAttribute('aria-pressed',String(writing));
 overview?.setAttribute('aria-pressed',String(dashboard));
 persistence.flush(); // Preserve the existing navigation save guarantee.
 if(!writing&&!dashboard)window.dispatchEvent(new Event('office-view'));
}
$('office-tab').onclick=()=>switchView(false);$('writing-tab').onclick=()=>switchView(true);
window.addEventListener('office-select-dashboard',()=>switchView(false,true));
$('view-replay').onclick=()=>{switchView(false);$('replay-start').click()};
$('new-project').onclick=()=>{readFields();const p=newProject();projects.unshift(p);selectedId=p.id;persistence.save();showProject()};
$('add-source').onclick=()=>{const p=active();if(p.sources.length>=12)return;p.sources.push({title:'',url:'',text:''});invalidateReview();persistence.save();renderSources()};
for(const id of ['topic','kind','draft'])$(id).addEventListener('input',changed);
$('editor-run').onclick=async()=>{
 if(busy)return;readFields();persistence.save();const p=active();
 if(p.topic.trim().length<3||p.sources.some(s=>!s.title.trim()||s.text.trim().length<20)){$('editor-status').textContent='Nhập chủ đề, tên nguồn và ít nhất 20 ký tự nội dung cho mỗi nguồn.';return}
 setBusy(true);$('editor-status').textContent='Đang chạy 12 bước biên tập…';
 try{
  const response=await fetch('/api/editorial',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({topic:p.topic,kind:p.kind,sources:p.sources}),signal:AbortSignal.timeout(45000)}),data=await response.json();
  if(!response.ok)throw Error(data.error||'API lỗi');
  Object.assign(p,{draft:data.draft,notes:data.notes,checks:data.checks,status:data.status});$('draft').value=p.draft;
  $('editor-status').textContent='Đã xử lý '+data.notes.length+' bước · '+data.stats.sources+' nguồn · '+data.stats.excerpts+' đoạn trích. Chưa xác minh độc lập.';persistence.save();renderEvents();
 }catch(error){$('editor-status').textContent='Không hoàn tất: '+error.message}finally{setBusy(false)}
};
$('approve-draft').onclick=()=>{const p=active();if(p.status==='awaiting_approval'){p.status='approved';persistence.save();renderReview()}};
$('reject-draft').onclick=()=>{active().status='rejected';persistence.save();renderReview()};
$('export-draft').onclick=()=>{const p=active();if(p.status!=='approved')return;persistence.flush();const url=URL.createObjectURL(new Blob([p.draft],{type:'text/markdown;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download='ban-thao-'+p.id.slice(0,8)+'.md';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};
$('delete-project').onclick=()=>{if(confirm('Xóa dự án này trên trình duyệt?')){projects=projects.filter(p=>p.id!==selectedId);selectedId=projects[0]?.id;showProject();persistence.save()}};
selectedId=projects[0]?.id;showProject();
