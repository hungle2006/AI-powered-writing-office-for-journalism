import {createDraftPersistence} from './editor-storage.mjs?v=1';
import {validTaskId,importTask,exactContent,approved,recordVersion,compareVersion,exportHTML} from './editor-versions.mjs?v=1';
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
 const list=$('project-list'),wasFocused=list.contains(document.activeElement);
 const frag=document.createDocumentFragment();entries.clear();
 for(const p of projects){
  const button=document.createElement('button');button.className='project-entry';button.textContent=projectTitle(p);button.disabled=busy;button.setAttribute('aria-pressed',String(p.id===selectedId));
  button.onclick=()=>{readFields();persistence.save();selectedId=p.id;showProject()};entries.set(p.id,button);frag.append(button);
 }
 list.replaceChildren(frag);
 const selected=entries.get(selectedId);if(wasFocused&&selected&&!selected.disabled&&selected.getClientRects().length)selected.focus({preventScroll:true});
}
function readFields(){
 const p=active();if(!p)return;
 p.topic=$('topic').value;p.kind=$('kind').value;p.draft=$('draft').value;p.updated=Date.now();
 const title=projectTitle(p),button=entries.get(p.id);if(button&&button.textContent!==title)button.textContent=title;
 if($('editor-title').textContent!==(p.topic||'Bản thảo mới'))$('editor-title').textContent=p.topic||'Bản thảo mới';
}
function renderReview(){
 const p=active(),isApproved=approved(p),hasDraft=!!p.draft.trim();if(p.status==='approved'&&!isApproved){p.status='draft';delete p.approvedContent}const status=p.status;
 const stage=hasDraft?status:'empty';$('writing-review').dataset.stage=stage;
 const label=!hasDraft?'Chưa có nội dung · Chỉ tải được sau khi duyệt':({approved:'Đã duyệt trên thiết bị này',rejected:'Yêu cầu chỉnh sửa',awaiting_approval:'Chờ người dùng duyệt',manual_review:'Cần kiểm tra thủ công'})[status]||'Chưa duyệt';
 const reviewStatus=$('review-status');if(reviewStatus.textContent!==label)reviewStatus.textContent=label;
 const actions=$('writing-review-actions'),before=document.activeElement;
 $('request-draft-review').hidden=!hasDraft||isApproved||status==='awaiting_approval';
 $('approve-draft').hidden=$('reject-draft').hidden=status!=='awaiting_approval';
 actions.hidden=[...actions.children].every(b=>b.hidden);
 if(actions.contains(before)&&(before.hidden||actions.hidden))reviewStatus.focus({preventScroll:true});
 $('approve-draft').disabled=busy||status!=='awaiting_approval';$('reject-draft').disabled=busy||status!=='awaiting_approval';$('export-draft').disabled=busy||!isApproved;$('export-draft-html').disabled=busy||!isApproved;$('request-draft-review').disabled=busy||!hasDraft||status==='awaiting_approval'||status==='approved';$('save-draft-version').disabled=busy||!hasDraft;$('restore-draft-version').disabled=busy||!$('draft-version-list').value;
}
function renderEvents(){
 const p=active(),frag=document.createDocumentFragment();
 for(const note of p.notes||[]){const el=document.createElement('div');el.className='event';el.textContent=note.agent.toUpperCase()+' · '+note.message;frag.append(el)}
 $('editor-events').replaceChildren(frag);window.officeReplayNotes=p.notes||[];
 window.dispatchEvent(new CustomEvent('office-workflow',{detail:window.officeReplayNotes}));$('view-replay').disabled=window.officeReplayNotes.length!==12;
}
function invalidateReview(){
 const p=active();
 if(p.status==='draft'&&!(p.notes||[]).length&&!(p.checks||[]).length)return false;
 p.status='draft';delete p.approvedContent;p.notes=[];p.checks=[];renderReview();renderEvents();return true;
}
function changed(){readFields();if(!invalidateReview())renderReview();persistence.mark()}
function renderSources(){
 const p=active(),frag=document.createDocumentFragment();
 p.sources.forEach((source,index)=>{
  const card=document.createElement('div');card.className='source-card';
  const heading=document.createElement('div');heading.className='writing-source-card-heading';
  const number=document.createElement('span');number.textContent='Nguồn '+(index+1);heading.append(number);
  const remove=document.createElement('button');remove.type='button';remove.textContent='Xóa';remove.setAttribute('aria-label','Xóa nguồn '+(index+1));remove.disabled=busy||p.sources.length===1;
  remove.onclick=()=>{p.sources.splice(index,1);invalidateReview();persistence.save();renderSources();const cards=$('source-list').children;(cards[Math.min(index,cards.length-1)]?.querySelector('input')||$('add-source')).focus()};
  heading.append(remove);card.append(heading);
  for(const [key,title,placeholder,limit] of [['title','Tên nguồn','Ví dụ: Thông báo của thư viện',180],['url','URL (tùy chọn)','https://…',1500],['text','Nội dung tài liệu (ít nhất 20 ký tự)','Dán đoạn tài liệu liên quan…',10000]]){
   const label=document.createElement('label');label.className='writing-source-field';
   const caption=document.createElement('span');caption.textContent=title;
   const field=document.createElement(key==='text'?'textarea':'input');field.placeholder=placeholder;field.setAttribute('aria-label',title+' '+(index+1));field.maxLength=limit;if(key==='text')field.rows=4;if(key==='url')field.inputMode='url';field.value=source[key]||'';field.disabled=busy;
   field.oninput=()=>{source[key]=field.value;changed()};label.append(caption,field);card.append(label);
  }
  frag.append(card);
 });
 $('source-list').replaceChildren(frag);
 $('writing-source-count').textContent=p.sources.length+' / 12 nguồn';
 $('add-source').disabled=busy||p.sources.length>=12;
}
function showProject(){
 if(!active()){const p=newProject();projects.unshift(p);selectedId=p.id;persistence.save()}
 const p=active();$('topic').value=p.topic;$('kind').value=p.kind;$('draft').value=p.draft;$('editor-title').textContent=p.topic||'Bản thảo mới';$('editor-status').textContent='Xử lý theo quy tắc · không kiểm chứng độc lập';
 renderSources();renderProjects();renderEvents();renderVersions();renderReview();const origin=p.origin;$('draft-origin').hidden=!origin;$('draft-origin').textContent=origin?'Nhập từ Agent '+origin.role+' · '+origin.model+' · '+origin.request_id+' · Bản sao cục bộ, không đồng bộ hoặc kế thừa quyết định Cloud.':'';
}
function setBusy(value){
 busy=value;for(const id of ['topic','kind','draft','add-source','new-project','delete-project','editor-run','import-agent-draft'])$(id).disabled=value;
 $('add-source').disabled=value||active().sources.length>=12;
 const sources=$('source-list');for(const field of sources.querySelectorAll('input,textarea'))field.disabled=value;
 for(const button of sources.querySelectorAll('button'))button.disabled=value||active().sources.length===1;
 for(const button of entries.values())button.disabled=value;renderReview();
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
 window.dispatchEvent(new CustomEvent('office-view-changed',{detail:dashboard?'dashboard':writing?'writing':'office'}));
}
$('office-tab').onclick=()=>switchView(false);$('writing-tab').onclick=()=>switchView(true);
window.addEventListener('office-select-dashboard',()=>switchView(false,true));
$('view-replay').onclick=()=>{switchView(false);$('replay-start').click()};
$('new-project').onclick=()=>{readFields();const p=newProject();projects.unshift(p);selectedId=p.id;persistence.save();showProject()};
$('add-source').onclick=()=>{const p=active();if(p.sources.length>=12)return;p.sources.push({title:'',url:'',text:''});invalidateReview();persistence.save();renderSources();$('source-list').lastElementChild.querySelector('input').focus()};
for(const id of ['topic','kind','draft'])$(id).addEventListener('input',changed);
$('editor-run').onclick=async()=>{
 if(busy)return;readFields();persistence.save();const p=active();
 if(p.topic.trim().length<3||p.sources.some(s=>!s.title.trim()||s.text.trim().length<20)){$('editor-status').textContent='Nhập chủ đề, tên nguồn và ít nhất 20 ký tự nội dung cho mỗi nguồn.';return}
 setBusy(true);$('editor-status').textContent='Đang chạy 12 bước biên tập…';
 try{
  const response=await fetch('/api/editorial',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({topic:p.topic,kind:p.kind,sources:p.sources}),signal:AbortSignal.timeout(45000)}),data=await response.json();
  if(!response.ok)throw Error(data.error||'API lỗi');
  delete p.approvedContent;Object.assign(p,{draft:data.draft,notes:data.notes,checks:data.checks,status:data.status});$('draft').value=p.draft;
  $('editor-status').textContent='Đã xử lý '+data.notes.length+' bước · '+data.stats.sources+' nguồn · '+data.stats.excerpts+' đoạn trích. Chưa xác minh độc lập.';persistence.save();renderEvents();
 }catch(error){$('editor-status').textContent='Không hoàn tất: '+error.message}finally{setBusy(false)}
};
$('request-draft-review').onclick=()=>{if(busy)return;readFields();const p=active();if(p.draft.trim()&&confirm('Tôi đã kiểm tra nguồn và hiểu bản thảo chưa được kiểm chứng độc lập. Đưa nội dung hiện tại vào duyệt?')){p.status='awaiting_approval';delete p.approvedContent;persistence.save();renderReview()}};
$('approve-draft').onclick=()=>{if(busy)return;readFields();const p=active();if(p.status==='awaiting_approval'&&p.draft.trim()&&confirm('Phê duyệt chính xác bản thảo và nguồn hiện tại trên thiết bị này? Không tự xuất bản.')){p.approvedContent=exactContent(p);p.status='approved';persistence.save();renderReview()}};
$('reject-draft').onclick=()=>{if(busy||active().status!=='awaiting_approval')return;active().status='rejected';delete active().approvedContent;persistence.save();renderReview()};
function download(p,text,type,extension){persistence.flush();const url=URL.createObjectURL(new Blob([text],{type})),a=document.createElement('a');a.href=url;a.download='ban-thao-'+p.id.slice(0,8)+extension;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
$('export-draft').onclick=()=>{if(busy)return;readFields();const p=active();if(!approved(p)){renderReview();return}download(p,p.draft,'text/markdown;charset=utf-8','.md')};
$('export-draft-html').onclick=()=>{if(busy)return;readFields();const p=active();if(!approved(p)){renderReview();return}download(p,exportHTML(p),'text/html;charset=utf-8','.html')};
function renderVersions(){
 const p=active(),list=$('draft-version-list');list.replaceChildren(new Option('Chọn mốc phiên bản',''));
 for(const [i,v] of (p.versions||[]).entries())list.add(new Option(new Date(v.at).toLocaleString('vi-VN')+' · '+v.draft.length+' ký tự',String(i)));
 list.value='';$('draft-version-preview').hidden=true;$('draft-version-preview').textContent='';$('draft-version-status').textContent=(p.versions||[]).length+' / 8 mốc lưu; chỉ lưu nội dung bản thảo.';$('restore-draft-version').disabled=true;
}
$('save-draft-version').onclick=()=>{if(busy)return;readFields();const p=active();try{p.versions=recordVersion(p);persistence.save();renderVersions()}catch(e){$('draft-version-status').textContent=e.message}};
$('draft-version-list').onchange=()=>{const p=active(),i=$('draft-version-list').value,v=i===''?null:p.versions?.[Number(i)];$('restore-draft-version').disabled=busy||!v;$('draft-version-preview').hidden=!v;$('draft-version-preview').textContent=v?.draft||'';if(v){const d=compareVersion(v.draft,$('draft').value);$('draft-version-status').textContent='So với hiện tại: '+d.unchanged+' dòng đầu/cuối giống nhau; '+d.removed+' dòng vùng cũ, '+d.added+' dòng vùng mới.'}};
$('restore-draft-version').onclick=()=>{if(busy)return;const p=active(),i=$('draft-version-list').value,v=i===''?null:p.versions?.[Number(i)];if(!v||!confirm('Khôi phục nội dung mốc đã chọn? Bản hiện tại sẽ được lưu thành một mốc nếu vừa giới hạn.'))return;readFields();try{if(p.draft.trim())p.versions=recordVersion(p)}catch(e){$('draft-version-status').textContent=e.message;return}p.draft=v.draft;$('draft').value=v.draft;invalidateReview();persistence.save();renderVersions();renderReview();$('draft').dispatchEvent(new Event('input',{bubbles:true}))};
const importId=new URL(location.href).searchParams.get('importTask');
if(validTaskId(importId)){
 $('import-agent-draft').hidden=false;$('import-draft-status').hidden=false;$('import-draft-status').textContent='Chỉ nhập khi bạn đồng ý lưu bản sao trên trình duyệt này (không cách ly theo tài khoản Cloud).';
 $('import-agent-draft').onclick=async()=>{
  if(busy||!confirm('Nhập bản thảo từ tài khoản Google hiện tại và lưu bản sao vào bộ nhớ trình duyệt? Người dùng khác trên cùng hồ sơ trình duyệt có thể thấy bản sao.'))return;
  readFields();persistence.save();setBusy(true);$('import-draft-status').textContent='Đang xác minh quyền và đọc bản thảo…';
  try{
   const r=await fetch('/api/cloud',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'ai_account_task',request_id:importId}),signal:AbortSignal.timeout(20000)});
   if(!r.ok)throw Error('Không truy cập được bản nháp. Kiểm tra đăng nhập và quyền.');
   const data=await r.json(),p=importTask(data.task,importId,crypto.randomUUID());
   projects.unshift(p);selectedId=p.id;showProject();persistence.save();
   $('import-draft-status').textContent='Đã nhập vào dự án mới trong phiên này. Kiểm tra trạng thái lưu; cần duyệt lại.';
   const url=new URL(location.href);url.searchParams.delete('importTask');history.replaceState(null,'',url);$('import-agent-draft').hidden=true;
  }catch(e){$('import-draft-status').textContent=e.message}
  finally{setBusy(false)}
 };
}

$('delete-project').onclick=()=>{if(confirm('Xóa dự án này trên trình duyệt?')){projects=projects.filter(p=>p.id!==selectedId);selectedId=projects[0]?.id;showProject();persistence.save()}};
selectedId=projects[0]?.id;showProject();
