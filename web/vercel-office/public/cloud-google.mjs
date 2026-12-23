import {mountGitHubRepository} from './github-repository.mjs?v=1';
import {verifiedPublicationBytes} from './scientific-download.mjs?v=1';
import {createNativeSearchPanel} from './native-search-panel.mjs?v=render-wake-1';
import {availablePdfPages,importPdfPages,defaultPdfPages} from './scientific-page-import.mjs';
import {importOaBlocks} from './scientific-oa-import.mjs';
import {captureWorkflowReturn,clearWorkflowReturn,savedWorkflowHref} from './harness-entry.mjs?v=workflow-return-1';
const $=id=>document.getElementById(id);let sessionOwner=null,current=null,busy=false,dirty=false,scientificResult=null,oaDocument=null;
let appwriteAvailable=false,appwritePreview=null,appwriteStatusContext=null;
let fermyonAvailable=false,fermyonPreview=null,fermyonStatusContext=null;
const status=s=>{$('cloud-status').textContent=s;};
captureWorkflowReturn();
const workflowReturnLink=$('cloud-workflow-return');
function renderWorkflowReturn(){
 const href=sessionOwner?savedWorkflowHref():null;
 workflowReturnLink.hidden=!href;
 if(href)workflowReturnLink.setAttribute('href',href);
 else workflowReturnLink.removeAttribute('href');
}
workflowReturnLink.addEventListener('click',event=>{
 const href=sessionOwner?savedWorkflowHref():null;
 if(!href){event.preventDefault();renderWorkflowReturn();return}
 clearWorkflowReturn();
});
window.addEventListener('hashchange',()=>{captureWorkflowReturn();renderWorkflowReturn()});
window.addEventListener('pageshow',event=>{if(event.persisted)renderWorkflowReturn()});

let connectionIssue='';
const connectionBadge=()=>document.querySelector('.connection-bar');
const currentOwnerRequest=(owner,action)=>Boolean(owner&&owner===sessionOwner&&action!=='status'&&action!=='logout');
const readCloudActions=new Set(['status','get','list','history','version','search_live_status','github_repository_read']);
function connectionFailure(owner,action,message,uncertain,advise=uncertain){
 const sameOwner=currentOwnerRequest(owner,action);
 const next=advise&&action!=='status'
  ?(readCloudActions.has(action)?' Kiểm tra lại khi có kết nối.':' Chưa xác minh được kết quả. Kiểm tra trạng thái trước khi thực hiện lại.')
  :'';
 const copy=message+next+(sameOwner&&dirty?' Thay đổi chưa lưu vẫn ở trong tab này.':'');
 if(sameOwner){
  if(uncertain)connectionBadge().dataset.connected='unknown';
  connectionIssue=copy;status(copy);
 }
 return Error(copy);
}
async function api(action,data={}){
 const owner=sessionOwner;let r;
 try{r=await fetch('/api/cloud',{method:'POST',headers:{'Content-Type':'application/json'},credentials:'same-origin',cache:'no-store',body:JSON.stringify({action,...data})})}
 catch{throw connectionFailure(owner,action,'Không kết nối được Cloud.',true)}
 if(r.status===401&&currentOwnerRequest(owner,action))
  throw connectionFailure(owner,action,'Phiên Cloud không còn được xác thực. Hãy giữ lại nội dung chưa lưu trước khi tải lại.',true,false);
 if(r.status===403&&currentOwnerRequest(owner,action))
  throw connectionFailure(owner,action,'Thao tác này không được phép.',false);
 if(r.status>=500)throw connectionFailure(owner,action,'Cloud chưa phản hồi ổn định.',true);
 let d;try{d=await r.json()}catch{throw connectionFailure(owner,action,'Chưa xác minh được phản hồi từ Cloud.',true)}
 if(!r.ok)throw Error(d.error||'Cloud lỗi');
 if(currentOwnerRequest(owner,action)){
  if(connectionBadge().dataset.connected==='unknown')connectionBadge().dataset.connected='true';
  if(connectionIssue&&$('cloud-status').textContent===connectionIssue)status('Đã kết nối cloud');
  connectionIssue='';
 }
 return d;
}
const nativeSearch=createNativeSearchPanel($,api,()=>busy);
const githubRepository=mountGitHubRepository($,api);
async function act(fn){if(busy)return;busy=true;document.querySelectorAll('.cloud button:not(#github-repository-panel button)').forEach(b=>b.disabled=true);controls();try{await fn()}catch(e){status(e.message)}finally{busy=false;document.querySelectorAll('.cloud button:not(#github-repository-panel button)').forEach(b=>b.disabled=false);controls()}}
function controls(){scientificControls();nativeSearch.controls();githubRepository.controls(busy);updateSourceEntry();for(const id of ['topic','kind','draft','sources'])$(id).disabled=busy;$('empty-create').disabled=busy;$('empty-import').disabled=busy;for(const id of ['save','run','approve','reject','export','delete'])$(id).disabled=busy||!current;for(const id of ['run','approve','reject','export'])$(id).disabled||=dirty;for(const id of ['approve','reject'])$(id).disabled||=current?.status!=='awaiting_approval';$('export').disabled||=current?.status!=='approved'}
const projectStatus={draft:'Bản nháp',awaiting_approval:'Chờ duyệt',approved:'Đã duyệt',rejected:'Cần chỉnh sửa'};
const sourceFields=['source-title','source-url','source-text'];
function updateSourceEntry(){for(const id of sourceFields)$(id).disabled=busy||!current;
 $('source-add').disabled=busy||!current||!sourceFields.some(id=>$(id).value.trim());}
function clearSourceEntry(){for(const id of sourceFields)$(id).value='';}
for(const id of sourceFields)$(id).oninput=()=>{dirty=true;controls()};
$('source-add').onclick=()=>{
 if($('source-add').disabled)return;
 try{
  const sources=JSON.parse($('sources').value);
  if(!Array.isArray(sources))throw Error('JSON nguồn phải là một danh sách.');
  if(sources.length>=12)throw Error('Dự án đã có tối đa 12 nguồn.');
  const [title,url,text]=sourceFields.map(id=>$(id).value.trim());
  const first=sources[0];
  if(sources.length===1&&first?.title===''&&first.url===''&&first.text==='')sources[0]={title,url,text};
  else sources.push({title,url,text});
  $('sources').value=JSON.stringify(sources,null,2);
  clearSourceEntry();dirty=true;controls();status('Đã thêm nguồn vào bản nháp. Lưu phiên bản để giữ thay đổi.');
 }catch(e){status(e instanceof SyntaxError?'JSON nguồn không hợp lệ. Mở phần chỉnh sửa JSON để kiểm tra.':e.message)}
};
function filterProjects(){
 const query=$('project-filter').value.trim().toLocaleLowerCase('vi');
 const projects=Array.from($('cloud-projects').children);
 let count=0;
 for(const item of projects){item.hidden=!item.dataset.projectLabel.toLocaleLowerCase('vi').includes(query);if(!item.hidden)count++}
 $('project-count').textContent=query?count+'/'+projects.length:projects.length;
 $('library-empty').hidden=count>0;
 $('library-empty').textContent=query?'Không tìm thấy dự án phù hợp.':'Chưa có dự án cloud.';
}
$('project-filter').oninput=filterProjects;
function guard(){return !dirty||confirm('Bỏ thay đổi chưa lưu?')}
function show(p){resetScientific();clearSourceEntry();current=p;renderKnowledgeSources();renderScientificRecords();dirty=false;$('project').hidden=!p;$('cloud-empty').hidden=!!p;for(const b of $('cloud-projects').children)b.setAttribute('aria-current',String(b.dataset.id===p?.id));if(!p){$('events').textContent='';controls();return}for(const k of ['topic','kind','draft'])$(k).value=p[k]||'';$('sources').value=JSON.stringify(p.sources,null,2);$('revision').textContent='Phiên bản '+p.revision+' · '+(projectStatus[p.status]||p.status);$('events').textContent=(p.notes||[]).map(x=>x.agent+' · '+x.message).join('\n');controls()}
async function list(){const {projects}=await api('list');$('cloud-projects').replaceChildren();$('project-count').textContent=projects.length;$('library-empty').hidden=projects.length>0;$('empty-title').textContent=projects.length?'Chọn một bản thảo':'Bắt đầu bản thảo mới';$('empty-description').textContent=projects.length?'Mở dự án trong thư viện hoặc tạo một bài viết mới.':'Tạo dự án mới hoặc nhập bản nháp từ thiết bị để tiếp tục công việc.';for(const p of projects){const b=document.createElement('button'),name=document.createElement('strong'),meta=document.createElement('small');b.type='button';b.dataset.id=p.id;b.setAttribute('aria-current',String(current?.id===p.id));name.textContent=p.topic||'Chưa đặt tên';b.dataset.projectLabel=name.textContent;meta.textContent=(projectStatus[p.status]||'Bản nháp')+' · v'+p.revision;b.append(name,meta);b.onclick=()=>act(async()=>{if(!guard())return;show((await api('get',{id:p.id})).project);await history();status('Đã tải dự án')});$('cloud-projects').append(b)}filterProjects()}
async function history(){const box=$('history');box.replaceChildren();if(!current)return;const {revisions}=await api('history',{id:current.id});for(const v of revisions){const b=document.createElement('button');b.textContent='v'+v.revision+' · '+new Date(v.created_at).toLocaleString('vi-VN');b.onclick=()=>act(async()=>{if(!guard())return;clearSourceEntry();const {snapshot}=await api('version',{id:current.id,revision:v.revision});for(const k of ['topic','kind','draft'])$(k).value=snapshot[k]||'';$('sources').value=JSON.stringify(snapshot.sources,null,2);dirty=true;status('Đang xem phiên bản cũ; lưu sẽ tạo phiên bản mới');controls()});box.append(b)}}
let loginOptions={google:false,github:false};
function renderLoginOptions(user){
 const google=$('google-login');
 if(loginOptions.google){google.setAttribute('href','/api/cloud?google=start');google.removeAttribute('aria-disabled')}
 else{google.removeAttribute('href');google.setAttribute('aria-disabled','true')}
 $('github-login').hidden=!loginOptions.github;
 $('google-config-note').hidden=Boolean(user||loginOptions.google);
 $('cloud-session-google').hidden=!loginOptions.google;
 $('cloud-session-github').hidden=!loginOptions.github;
 $('cloud-session-sign-ins').hidden=!user||!(loginOptions.google||loginOptions.github);
}
async function auth(user,githubConfig=null){githubRepository.reset(user?githubConfig:null);sessionOwner=user?.id??null;renderLoginOptions(user);renderWorkflowReturn();nativeSearch.setUser(user);$('cloud-downloads').hidden=!user;$('auth').hidden=!!user;$('workspace').hidden=!user;$('logout').hidden=!user;document.querySelector('.connection-bar').dataset.connected=String(!!user);$('account').textContent=user?.email||'';if(user){await list();status('Đã kết nối cloud')}else{$('project-filter').value='';$('cloud-projects').replaceChildren();filterProjects();show(null);status('Đăng nhập để quản lý dự án cloud')}}
$('logout').onclick=()=>act(async()=>{if(!guard())return;await api('logout');clearWorkflowReturn();await auth(null)});
$('create').onclick=()=>act(async()=>{if(!guard())return;show((await api('create',{project:{sources:[{title:'',url:'',text:''}]}})).project);await list();await history()});
$('import').onclick=()=>act(async()=>{if(!guard())return;const p=JSON.parse(localStorage.getItem('ai-office-projects-v018')||'[]');if(!p.length){status('Không có bản nháp trên thiết bị');return}const i=prompt(p.map((x,i)=>(i+1)+'. '+(x.topic||'Chưa đặt tên')).join('\n')+'\nNhập số dự án muốn sao chép');if(i===null)return;const x=p[Number(i)-1];if(!x||!confirm('Sao chép dự án và nguồn tài liệu lên tài khoản cloud hiện tại?'))return;show((await api('create',{project:x})).project);await list();await history();status('Đã sao chép; bản cục bộ không bị xóa')});
for(const id of ['topic','kind','draft','sources'])$(id).oninput=()=>{dirty=true;controls()};
$('save').onclick=()=>act(async()=>{
 if(sourceFields.some(id=>$(id).value.trim()))throw Error('Thêm nguồn đang nhập vào bản nháp trước khi lưu phiên bản.');
 let sources;try{sources=JSON.parse($('sources').value)}catch{throw Error('JSON nguồn không hợp lệ')}
 const {project}=await api('save',{id:current.id,revision:current.revision,project:{topic:$('topic').value,kind:$('kind').value,draft:$('draft').value,sources}});
 show(project);
 const saved='Đã lưu phiên bản '+project.revision+'.';
 // Do not let failures from the later read-only refresh erase a confirmed save.
 status(saved);
 $('history').replaceChildren();
 try{await list()}
 catch{status(saved+' Chưa cập nhật được danh sách và lịch sử.');return}
 try{await history()}
 catch{$('history').replaceChildren();status(saved+' Chưa cập nhật được lịch sử.');return}
 status(saved);
});
for(const action of ['run','approve','reject'])$(action).onclick=()=>act(async()=>{if(dirty)throw Error('Lưu thay đổi trước');show((await api(action,{id:current.id,revision:current.revision})).project);await list();await history();status('Đã cập nhật · '+current.status)});
$('delete').onclick=()=>act(async()=>{if(!current||!confirm('Xóa dự án cloud và lịch sử của nó?'))return;await api('delete',{id:current.id,revision:current.revision});show(null);await list();$('history').replaceChildren();status('Đã xóa dự án')});
$('export').onclick=()=>{if(dirty||current?.status!=='approved')return;const a=document.createElement('a');const url=URL.createObjectURL(new Blob([current.draft],{type:'text/markdown;charset=utf-8'}));a.href=url;a.download='ban-thao-'+current.id.slice(0,8)+'.md';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)};

function setScientificResult(result){
 scientificResult=result;
 $('scientific-pages').value=defaultPdfPages(result,current?.sources?.length??12);
 const pages=availablePdfPages(result);
 $('scientific-page-options').textContent=pages.length?'Trang có văn bản: '+pages.join(', '):'Không có trang đủ điều kiện để thêm.';
}
function presentScientific(result, record){
 const summary=$('scientific-summary'),technical=$('scientific-technical'),raw=$('scientific-result');
 summary.replaceChildren();summary.hidden=true;technical.open=false;technical.hidden=!result;raw.textContent='';
 if(!result)return;
 const {content_base64,...view}=result;
 raw.textContent=JSON.stringify(record?{...record,result:view}:view,null,2);
 const add=(parent,tag,label,className)=>{
  const e=document.createElement(tag);e.textContent=label;if(className)e.className=className;parent.append(e);return e;
 };
 if(result.operation==='statistics'&&Number.isFinite(result.sample_variance)){
  add(summary,'small',record?'Kết quả đã lưu':'Thống kê mô tả','science-receipt-label');
  add(summary,'h4','Phương sai mẫu: '+result.sample_variance);
  add(summary,'p','Số quan sát: '+result.n+' · Trung bình: '+result.mean+' · Trung vị: '+result.median);
  add(summary,'p','Độ lệch chuẩn mẫu: '+result.sample_sd+' · Phương sai chia cho n − 1.','science-receipt-note');
  summary.hidden=false;
  return;
 }
 if(result.method==='normal_z_power_one_sample_two_sided'&&Number.isFinite(result.power_estimate)){
  add(summary,'small',record?'Kế hoạch đã lưu':'Tính trước nghiên cứu','science-receipt-label');
  add(summary,'h4','Power dự kiến: '+(result.power_estimate*100).toLocaleString('vi-VN',{maximumFractionDigits:4})+'%');
  add(summary,'p','Cỡ mẫu dự kiến: '+result.planned_sample_size+' · Δ/σ: '+result.standardized_effect+' · α: '+result.alpha);
  add(summary,'p','z-test hai phía, một mẫu. Giả định quan sát độc lập, phân phối chuẩn và biết độ lệch chuẩn tổng thể. Không phải p-value hay kết quả quan sát.','science-receipt-note');
  summary.hidden=false;
  return;
 }
 if(result.operation==='citation'&&result.registry==='crossref'&&Array.isArray(result.editorial_updates?.notices)){
  const {notices,limited}=result.editorial_updates;
  const labels={retraction:'Thu hồi',partial_retraction:'Thu hồi một phần',withdrawal:'Rút bài',
   removal:'Gỡ bài',expression_of_concern:'Cảnh báo quan ngại',correction:'Đính chính',
   erratum:'Đính chính',corrigendum:'Đính chính',addendum:'Bổ sung',reinstatement:'Khôi phục',
   clarification:'Làm rõ',new_version:'Phiên bản mới',new_edition:'Ấn bản mới',
   retraction_with_replacement:'Thu hồi và thay thế',other_update:'Cập nhật khác'};
  add(summary,'small',(record?'Kết quả đã lưu':'Kết quả tra DOI')+' · Crossref','science-receipt-label');
  add(summary,'h4',result.records?.[0]?.title||'Metadata DOI');
  if(notices.length){
   const list=add(summary,'ul','');
   for(const notice of notices){
    const direction=notice.direction==='updated_by'?'Ghi nhận trên tài liệu này':'Thông báo về tài liệu khác';
    const type=labels[notice.type]||labels.other_update;
    add(list,'li',direction+': '+type+(notice.doi?' · DOI liên quan: '+notice.doi:'')+
     (notice.source==='retraction-watch'?' · Retraction Watch':notice.source==='publisher'?' · Nhà xuất bản':''));
   }
  }else add(summary,'p','Không thấy thông báo biên tập trong phản hồi này.');
  add(summary,'p',(limited?'Một phần dữ liệu thông báo không đọc được hoặc bị giới hạn. ':'')+
   'Metadata không xác nhận tình trạng hiện tại hoặc nội dung bài. Kiểm tra thêm từ nhà xuất bản.','science-receipt-note');
  summary.hidden=false;
  return;
 }
 const doc=result.document;
 if(!doc||!Array.isArray(result.matches)||!result.matches.length){technical.open=true;return}
 const ncbi=/^PMC[1-9]\d{0,9}$/.test(doc.pmcid)&&doc.url==='https://pmc.ncbi.nlm.nih.gov/articles/'+doc.pmcid+'/';
 add(summary,'small',(record?'Kết quả đã lưu':'Kết quả vừa đọc')+(ncbi?' · NCBI PubMed Central':''),'science-receipt-label');
 add(summary,'h4',doc.title||doc.pmcid||'Đoạn trích toàn văn');
 const meta=add(summary,'dl','','science-receipt-meta');
 const fact=(label,value)=>{if(value){const item=add(meta,'div','');add(item,'dt',label);add(item,'dd',value)}};
 fact('PMCID',doc.pmcid);
 const cc=/^https:\/\/creativecommons\.org\/licenses\/by\/([\d.]+)\/$/.exec(doc.license_url);
 fact('Giấy phép',cc?'CC BY '+cc[1]:doc.license_url==='https://creativecommons.org/publicdomain/zero/1.0/'?'CC0 1.0':doc.license_url);
 if([doc.first_block,doc.last_block,doc.total_blocks].every(Number.isSafeInteger)){
  fact('Phạm vi đã đọc',doc.first_block+'–'+doc.last_block+' / '+doc.total_blocks+' đoạn');
 }
 if(ncbi||(/^PMC[1-9]\d{0,9}$/.test(doc.pmcid)&&doc.url==='https://europepmc.org/articles/'+doc.pmcid)){
  const link=add(summary,'a','Mở bài gốc ↗');link.href=doc.url;link.target='_blank';link.rel='noopener noreferrer';
 }
 add(summary,'p','Đoạn trích từ nguồn gốc, chưa kiểm chứng nhận định.','science-receipt-note');
 const excerpts=add(summary,'ol','','science-excerpts');
 result.matches.forEach((match,i)=>{
  if(typeof match?.text!=='string'||!match.text.trim())return;
  const item=add(excerpts,'li','');
  const n=Number.isSafeInteger(doc.first_block)?doc.first_block+i:i+1;
  const offsets=Number.isSafeInteger(match.start)&&Number.isSafeInteger(match.end)?' · Vị trí ký tự '+match.start+'–'+match.end:'';
  add(item,'h5','Đoạn '+n+offsets);
  const section=typeof match.title==='string'&&typeof doc.title==='string'&&match.title.startsWith(doc.title+' · ')?match.title.slice(doc.title.length+3):null;
  if(section)add(item,'small',section);
  add(item,'blockquote',match.text);
 });
 summary.hidden=false;
}
function resetScientific(){setScientificResult(null);oaDocument=null;presentScientific(null);$('scientific-status').textContent='';$('scientific-public').checked=false;$('scientific-retain').checked=false;$('scientific-pdf').value='';$('scientific-ocr').checked=false;$('scientific-ocr-start').value='1';$('scientific-oa-start').value='1'}
function renderKnowledgeSources(){
 const el=$('scientific-knowledge-source');
 el.replaceChildren(new Option('Tất cả nguồn đã lưu',''));
 for(const [i,row] of (current?.sources??[]).entries()){
  const id='S'+(i+1),title=(typeof row?.title==='string'&&row.title.trim())||'Nguồn chưa đặt tên';
  el.add(new Option(id+' · '+title,id));
 }
 el.value='';
}
function renderScientificRecords(){const el=$('scientific-record-list');el.replaceChildren(new Option('Chọn kết quả',''));for(const r of current?.scientific_records||[])el.add(new Option(r.operation+' · v'+r.project_revision+' · '+r.created_at.slice(0,10),r.record_id));}
const scienceCards=Array.from(document.querySelectorAll('[data-science-tool]'));
for(const card of scienceCards)card.onclick=()=>{
 const operation=$('scientific-operation');
 if(card.disabled||operation.value===card.dataset.scienceTool)return;
 operation.value=card.dataset.scienceTool;
 operation.dispatchEvent(new Event('input',{bubbles:true}));
};
const appwriteDestination='https://sgp.cloud.appwrite.io/v1/functions/office-statistics-pilot/executions';
const appwriteContext=()=>JSON.stringify([sessionOwner,current?.id,current?.revision,$('scientific-operation').value,$('scientific-method').value,$('scientific-values').value]);
function clearAppwritePreview(){appwritePreview=null;$('appwrite-metadata').hidden=true;$('appwrite-metadata').open=false;$('appwrite-consent').checked=false;$('appwrite-payload').textContent=''}
function appwriteControls(){
 const visible=appwriteAvailable&&!!sessionOwner&&$('scientific-operation').value==='statistics'&&$('scientific-method').value==='descriptive';
 if(dirty||!visible||appwriteStatusContext!==appwriteContext()){$('appwrite-status').textContent='';appwriteStatusContext=null;}
 $('appwrite-statistics').hidden=!visible;
 if(!visible||dirty||!current||(appwritePreview&&appwritePreview.context!==appwriteContext()))clearAppwritePreview();
 $('appwrite-preview').disabled=busy||dirty||!current||!$('scientific-values').value.trim();
 $('appwrite-consent').disabled=busy||!appwritePreview;
 $('appwrite-send').disabled=busy||!appwritePreview||!$('appwrite-consent').checked;
}
$('appwrite-consent').onchange=appwriteControls;
$('appwrite-preview').onclick=()=>act(async()=>{
 clearAppwritePreview();const context=appwriteContext();appwriteStatusContext=context;
 try{
  const parameters={method:'descriptive',values:JSON.parse($('scientific-values').value),include_variance:true};
  const request={id:current.id,revision:current.revision,parameters};
  const p=await api('scientific_appwrite_preview',request);
  if(dirty||context!==appwriteContext()||p.network_used!==false||p.destination!==appwriteDestination||typeof p.approved_sha256!=='string'||p.payload?.schema!=='office.statistics.worker.v1'||JSON.stringify(p.payload.values)!==JSON.stringify(parameters.values)||p.payload.method!=='descriptive'||p.payload.include_variance!==true)throw Error('Dãy số không khớp yêu cầu');
  appwritePreview={context,request,destination:p.destination,approved_sha256:p.approved_sha256};$('appwrite-payload').textContent=JSON.stringify({destination:p.destination,payload:p.payload},null,2);$('appwrite-metadata').hidden=false;$('appwrite-metadata').open=true;$('appwrite-status').textContent='Xem dãy số trước khi xác nhận. Chưa gửi tới Appwrite.';
 }catch(e){$('appwrite-status').textContent=e.message;throw e}
});
$('appwrite-send').onclick=()=>act(async()=>{
 const p=appwritePreview;if(!p||dirty||p.context!==appwriteContext()||!$('appwrite-consent').checked)throw Error('Cần xem và duyệt lại dãy số');
 clearAppwritePreview();appwriteStatusContext=p.context;$('appwrite-status').textContent='Đang đối chiếu…';
 try{const r=await api('scientific_appwrite_execute',{...p.request,destination:p.destination,approved_sha256:p.approved_sha256,consent:true});if(dirty||p.context!==appwriteContext()||r.schema!=='office.statistics.worker.v1'||r.verification!=='exact_local_match'||r.network_used!==true||r.project_revision!==p.request.revision)throw Error('Kết quả không khớp dự án');$('appwrite-status').textContent='Appwrite đã xác minh kết quả thống kê của '+r.n+' giá trị, khớp kết quả cục bộ. Không dùng AI.';
 }catch(e){$('appwrite-status').textContent=e.message;throw e}
});
const fermyonContext=()=>JSON.stringify([sessionOwner,current?.id,current?.revision,$('scientific-operation').value,$('scientific-query').value.trim(),$('scientific-knowledge-source').value]);
function clearFermyonPreview(){fermyonPreview=null;$('fermyon-metadata').hidden=true;$('fermyon-metadata').open=false;$('fermyon-consent').checked=false;$('fermyon-payload').textContent=''}
function fermyonControls(){
 const visible=fermyonAvailable&&!!sessionOwner&&$('scientific-operation').value==='knowledge';
 if(dirty||!visible||fermyonStatusContext!==fermyonContext()){$('fermyon-status').textContent='';fermyonStatusContext=null;}
 $('fermyon-receipts').hidden=!visible;
 if(!visible||dirty||!current||(fermyonPreview&&fermyonPreview.context!==fermyonContext()))clearFermyonPreview();
 $('fermyon-preview').disabled=busy||dirty||!current||!$('scientific-query').value.trim();
 $('fermyon-consent').disabled=busy||!fermyonPreview;
 $('fermyon-send').disabled=busy||!fermyonPreview||!$('fermyon-consent').checked;
}
$('fermyon-consent').onchange=fermyonControls;
$('fermyon-preview').onclick=()=>act(async()=>{
 clearFermyonPreview();const context=fermyonContext();fermyonStatusContext=context;const parameters={query:$('scientific-query').value.trim()};
 const source=$('scientific-knowledge-source').value;if(source)parameters.source_ids=[source];
 const request={id:current.id,revision:current.revision,parameters};
 try{const p=await api('scientific_receipt_rank_preview',request);if(dirty||context!==fermyonContext()||p.network_used!==false||p.destination!=='https://office-evidence-ranking-o2j5iqcm.fermyon.app/rank-receipts'||typeof p.approved_sha256!=='string'||!Array.isArray(p.payload?.candidates))throw Error('Metadata không khớp dự án');
  fermyonPreview={context,request,destination:p.destination,approved_sha256:p.approved_sha256};$('fermyon-payload').textContent=JSON.stringify({destination:p.destination,payload:p.payload},null,2);$('fermyon-metadata').hidden=false;$('fermyon-metadata').open=true;$('fermyon-status').textContent='Xem metadata trước khi xác nhận. Chưa gửi dữ liệu.';
 }catch(e){$('fermyon-status').textContent=e.message;throw e}
});
$('fermyon-send').onclick=()=>act(async()=>{
 const p=fermyonPreview;if(!p||dirty||p.context!==fermyonContext()||!$('fermyon-consent').checked)throw Error('Cần xem và duyệt lại metadata');
 clearFermyonPreview();fermyonStatusContext=p.context;$('fermyon-status').textContent='Đang kiểm tra metadata…';
 try{const r=await api('scientific_receipt_rank_execute',{...p.request,destination:p.destination,approved_sha256:p.approved_sha256,consent:true});if(dirty||p.context!==fermyonContext()||r.schema!=='office.evidence.rank-receipts.v1'||!Array.isArray(r.ranked))throw Error('Biên nhận không khớp dự án');$('fermyon-status').textContent=r.network_used?'Fermyon đã xác minh '+r.ranked.length+' ID và thứ tự điểm; không dùng AI.':'Không có bằng chứng phù hợp; chưa gửi dữ liệu.';
 }catch(e){$('fermyon-status').textContent=e.message;throw e}
});
function scientificControls(){
 fermyonControls();appwriteControls();
 const op=$('scientific-operation').value,provider=$('scientific-evidence-mode').value,oa=op==='evidence'&&['europepmc','ncbi'].includes(provider),network=['search','citation'].includes(op)||oa,record=!!$('scientific-record-list').value;
 for(const card of scienceCards){
  const selected=card.dataset.scienceTool===op;
  card.setAttribute('aria-pressed',String(selected));card.disabled=busy;
  if(selected)$('scientific-active-title').textContent=card.querySelector('strong').textContent;
 }
 $('scientific-context-note').hidden=!dirty;

 const scan=op==='evidence'&&!oa&&$('scientific-ocr').checked,pdfFile=!oa&&$('scientific-pdf').files?.length;
 const canRetain=op!=='publication'&&!(op==='evidence'&&(pdfFile||scan));
 $('scientific-retain-label').hidden=!canRetain;$('scientific-retain').disabled=busy||!canRetain;
 for(const id of ['scientific-operation','scientific-query','scientific-registry','scientific-public','scientific-pdf','scientific-ocr','scientific-ocr-start','scientific-method','scientific-values','scientific-paired','scientific-groups','scientific-planned-n','scientific-planned-effect','scientific-planned-alpha','scientific-format','scientific-record-list','scientific-evidence-mode','scientific-oa-start','scientific-oa-count'])$(id).disabled=busy;
 $('scientific-record-open').disabled=busy||dirty||!record;$('scientific-record-delete').disabled=busy||dirty||!record;
 $('scientific-query-label').hidden=!['search','citation','evidence','knowledge'].includes(op);
 $('scientific-knowledge-source-label').hidden=op!=='knowledge';
 $('scientific-knowledge-source').disabled=busy||dirty||op!=='knowledge'||!current?.sources?.length;
 $('scientific-registry-label').hidden=op!=='search';$('scientific-approve-label').hidden=!network;
 $('scientific-approve-text').textContent=oa&&provider==='ncbi'
  ?' Tôi đồng ý gửi đúng PMCID này đến NCBI PubMed Central (pmc.ncbi.nlm.nih.gov), không gửi nội dung riêng tư.'
  :' Tôi đồng ý gửi đúng từ khóa, DOI hoặc PMCID này tới nguồn công khai đã chọn, không chứa nội dung riêng tư.';
 $('scientific-evidence-mode-label').hidden=op!=='evidence';for(const id of ['scientific-oa-start-label','scientific-oa-count-label','scientific-oa-note'])$(id).hidden=!oa;
 $('scientific-oa-add').hidden=!scientificResult?.document;$('scientific-oa-add').disabled=busy||dirty||!scientificResult?.document;
 $('scientific-pdf-label').hidden=op!=='evidence'||oa;$('scientific-ocr-label').hidden=op!=='evidence'||oa;$('scientific-ocr-start-label').hidden=!scan;$('scientific-stats-label').hidden=op!=='statistics';$('scientific-format-label').hidden=op!=='publication';
 const power=op==='statistics'&&$('scientific-method').value==='normal_z_power_one_sample';
 $('scientific-power-fields').hidden=!power;
 for(const field of document.querySelectorAll('[data-science-sample]'))field.hidden=power;
 $('scientific-run').disabled=busy||dirty||!current||(network&&!$('scientific-public').checked)||(scan&&!pdfFile);
 $('scientific-download').disabled=busy||dirty||!scientificResult;
 const hasPages=!!scientificResult?.pages?.length;
 $('scientific-page-label').hidden=!hasPages;$('scientific-pages').disabled=busy||dirty||!hasPages;
 $('scientific-add-page').hidden=!hasPages;$('scientific-add-page').disabled=busy||dirty||!hasPages||!$('scientific-pages').value.trim();
}
for(const id of ['scientific-operation','scientific-query','scientific-knowledge-source','scientific-registry','scientific-pdf','scientific-ocr','scientific-ocr-start','scientific-method','scientific-values','scientific-paired','scientific-groups','scientific-planned-n','scientific-planned-effect','scientific-planned-alpha','scientific-format','scientific-evidence-mode','scientific-oa-start','scientific-oa-count']){
 $(id).oninput=()=>{if(['scientific-query','scientific-evidence-mode','scientific-operation'].includes(id))oaDocument=null;$('scientific-public').checked=false;$('scientific-retain').checked=false;setScientificResult(null);presentScientific(null);$('scientific-status').textContent='';scientificControls()};
}
$('scientific-public').onchange=scientificControls;
$('scientific-pages').oninput=scientificControls;
$('scientific-run').onclick=()=>act(async()=>{
 if(!current||dirty)throw Error('Lưu dự án trước khi dùng công cụ');
 const operation=$('scientific-operation').value,query=$('scientific-query').value.trim(),p={},expectedId=current.id,expectedRev=current.revision;
 const retain=$('scientific-retain').checked&&!$('scientific-retain-label').hidden;
 const provider=operation==='evidence'?$('scientific-evidence-mode').value:null;
 setScientificResult(null);presentScientific(null);$('scientific-status').textContent='Đang xử lý…';
 try{
  if(['europepmc','ncbi'].includes(provider)){
   if(!$('scientific-public').checked)throw Error('Cần xác nhận PMCID công khai');
   p.pmcid=query;p.approved_public_value=query;p.section_start=$('scientific-oa-start').valueAsNumber;p.section_count=$('scientific-oa-count').valueAsNumber;
   if(provider==='ncbi'){
    if($('scientific-ncbi-option').disabled||!sessionOwner)throw Error('NCBI chưa khả dụng');
    p.pmc_provider='ncbi';p.approved_destination='pmc.ncbi.nlm.nih.gov';
   }
   if(oaDocument?.pmcid===query&&p.section_start>1)p.expected_document_sha256=oaDocument.document_sha256;
   $('scientific-public').checked=false;
  }else if(operation==='search'||operation==='citation'){
   if(!$('scientific-public').checked)throw Error('Cần xác nhận truy vấn công khai');
   p[operation==='search'?'query':'doi']=query;p.approved_public_value=query;
   if(operation==='search')p.registry=$('scientific-registry').value;
   $('scientific-public').checked=false;
  }else if(operation==='evidence'||operation==='knowledge'){
   const file=operation==='evidence'?$('scientific-pdf').files[0]:null;
   const scan=operation==='evidence'&&$('scientific-ocr').checked;
   if(scan&&!file)throw Error('Chọn tệp PDF scan');
   if(file){
    if(file.size>(scan?2000000:300000))throw Error(scan?'PDF scan vượt 2 MB':'PDF văn bản vượt 300 KB');
    if(scan){
     const start=$('scientific-ocr-start').valueAsNumber;
     if(!Number.isInteger(start)||start<1||start>100)throw Error('Nhập trang bắt đầu từ 1 đến 100');
     p.pdf_ocr=true;p.ocr_page_start=start;
     $('scientific-status').textContent='Đang nhận dạng PDF scan…';
    }
    const bytes=new Uint8Array(await file.arrayBuffer());let raw='';
    for(let i=0;i<bytes.length;i+=8192)raw+=String.fromCharCode(...bytes.subarray(i,i+8192));p.pdf_base64=btoa(raw)
   }else {
    p.query=query;
    const source=$('scientific-knowledge-source').value;
    if(operation==='knowledge'&&source)p.source_ids=[source];
   }
  }else if(operation==='statistics'){p.method=$('scientific-method').value;
  if(p.method==='descriptive')p.include_variance=true;
  if(p.method==='normal_z_power_one_sample'){
   const planned_sample_size=$('scientific-planned-n').valueAsNumber,standardized_effect=$('scientific-planned-effect').valueAsNumber,alpha=$('scientific-planned-alpha').valueAsNumber;
   if(!Number.isInteger(planned_sample_size)||planned_sample_size<2||planned_sample_size>100000||!Number.isFinite(standardized_effect)||Math.abs(standardized_effect)>10||!Number.isFinite(alpha)||alpha<.000001||alpha>.2)throw Error('Nhập đúng cỡ mẫu, chênh lệch chuẩn hóa và mức ý nghĩa.');
   Object.assign(p,{planned_sample_size,standardized_effect,alpha});
  }else if(['anova','chi_square','fisher_exact','kruskal_wallis','levene_median'].includes(p.method))p.groups=JSON.parse($('scientific-groups').value);else{p.values=JSON.parse($('scientific-values').value);if(!['descriptive','holm','benjamini_hochberg'].includes(p.method))p.paired_values=JSON.parse($('scientific-paired').value)}}
  else if(operation==='publication')p.format=$('scientific-format').value;
  const result=await api('scientific_run',{id:expectedId,revision:expectedRev,operation,parameters:p,retain,...(provider==='ncbi'?{expected_owner:sessionOwner}:{})});
  if(current?.id!==expectedId||current?.revision!==expectedRev||dirty||result.schema!=='office.scientific.v1'||result.project_revision!==expectedRev||result.operation!==operation)throw Error('Kết quả không khớp dự án; tải lại trước khi tiếp tục');
  if(provider==='ncbi'&&(result.document?.pmcid!==query||result.document?.url!=='https://pmc.ncbi.nlm.nih.gov/articles/'+query+'/'))throw Error('Kết quả không khớp PMCID đã duyệt');
  if(p.source_ids&&(result.source_scope?.length!==1||result.source_scope[0]!==p.source_ids[0]))throw Error('Kết quả không khớp phạm vi nguồn đã chọn');
  if(retain){if(!result.retained||!Number.isSafeInteger(result.saved_project_revision))throw Error('Chưa xác minh lưu kết quả; tải lại dự án');const saved=(await api('get',{id:expectedId})).project;if(saved?.id!==expectedId||saved.revision<result.saved_project_revision||!saved.scientific_records?.some(r=>r.record_id===result.record_id))throw Error('Chưa xác minh kết quả đã lưu; tải lại dự án');show(saved);await list();await history()}
  setScientificResult(result);if(result.document)oaDocument=result.document;presentScientific(result);
  $('scientific-status').textContent=result.extraction_method==='ocr'
   ?'Đã OCR trang '+result.first_page+'–'+result.last_page+' / '+result.total_pages+
    (result.next_page?' · lượt sau bắt đầu từ trang '+result.next_page:'')+
    (result.pages.length?' · đối chiếu số liệu và dấu tiếng Việt trước khi lưu.'
     :' · không nhận dạng được văn bản trong lượt này; chưa có trích đoạn để thêm.')
   :result.document?'Đã đọc đoạn '+result.document.first_block+'–'+result.document.last_block+' / '+result.document.total_blocks+(result.document.next_block?' · lượt sau từ đoạn '+result.document.next_block:'')+' · trích xuất chưa kiểm chứng nhận định.'
   :'Hoàn tất công cụ · '+result.ai_tokens+' token AI · chưa xác minh khoa học.';
 }catch(e){$('scientific-status').textContent=e.message;throw e}
});
$('scientific-download').onclick=()=>act(async()=>{
 const r=scientificResult,owner=sessionOwner,project=current?.id,revision=current?.revision;
 if(!r||dirty)return;
 const bytes=r.operation==='publication'?await verifiedPublicationBytes(r):
  r.content_base64?Uint8Array.from(atob(r.content_base64),c=>c.charCodeAt(0)):r.content??JSON.stringify(r,null,2);
 if(dirty||r!==scientificResult||sessionOwner!==owner||current?.id!==project||current?.revision!==revision)throw Error('Kết quả tải đã thay đổi. Hãy mở lại kết quả.');
 const url=URL.createObjectURL(new Blob([bytes],{type:r.mime|| (r.content?'text/markdown':'application/json')})),a=document.createElement('a');
 a.href=url;a.download=r.filename||'scientific-result.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
$('scientific-record-list').onchange=scientificControls;
$('scientific-oa-add').onclick=()=>{
 if(!scientificResult?.document||dirty||busy)return;
 try{const imported=importOaBlocks(JSON.parse($('sources').value),scientificResult);$('sources').value=JSON.stringify(imported.rows,null,2);dirty=true;setScientificResult(null);
 const note='Đã thêm '+imported.added+' đoạn OA vào nguồn nháp. Đối chiếu bản gốc và lưu phiên bản trước khi dùng cho nhân sự.';$('scientific-status').textContent=note;status(note);controls();
 }catch(error){status(error.message)}
};
$('scientific-record-open').onclick=()=>{
 if(dirty||busy)return;
 const r=(current?.scientific_records||[]).find(r=>r.record_id===$('scientific-record-list').value);
 if(!r)return;
 setScientificResult(r.result);presentScientific(r.result,r);
 $('scientific-status').textContent='Kết quả lịch sử từ phiên bản '+r.project_revision+' · không phải xác minh hiện tại.';scientificControls();$('scientific-status').focus();
};
$('scientific-record-delete').onclick=()=>act(async()=>{
 if(dirty||!current)throw Error('Lưu thay đổi trước');
 const id=$('scientific-record-list').value;if(!id||!confirm('Xóa kết quả khỏi phiên bản hiện tại? Lịch sử phiên bản vẫn được giữ.'))return;
 show((await api('scientific_record_delete',{id:current.id,revision:current.revision,record_id:id,consent:true})).project);await list();await history();status('Đã xóa khỏi phiên bản hiện tại');
});
$('scientific-add-page').onclick=()=>{
 if(!scientificResult?.pages?.length||dirty||busy)return;
 try{const imported=importPdfPages(JSON.parse($('sources').value),scientificResult,$('scientific-pages').value);
 $('sources').value=JSON.stringify(imported.rows,null,2);dirty=true;setScientificResult(null);
 const note='Đã thêm '+imported.added+' trang PDF vào nguồn nháp'+(imported.duplicates?' · bỏ qua '+imported.duplicates+' trang trùng':'')+'. Hãy đối chiếu bản gốc và lưu phiên bản.';
 $('scientific-status').textContent=note;status(note);controls();
 }catch(e){$('scientific-status').textContent=e.message;status(e.message)}
};

$('empty-create').onclick=()=>$('create').click();$('empty-import').onclick=()=>$('import').click();
window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=''}});
act(async()=>{const r=await api('status');fermyonAvailable=!!r.user&&r.fermyonReceiptRankEnabled===true;appwriteAvailable=!!r.user&&r.appwriteStatsEnabled===true;const doaj=$('scientific-doaj-option');if(doaj)doaj.hidden=doaj.disabled=!(r.user&&r.scientificDoajEnabled===true);const oa=$('scientific-oa-option');oa.hidden=oa.disabled=!(r.user&&r.scientificOaFulltextEnabled===true);const ncbi=$('scientific-ncbi-option');ncbi.hidden=ncbi.disabled=!(r.user&&r.scientificNcbiFulltextEnabled===true);loginOptions={google:(r.googleLoginEnabled??r.configured)===true,github:r.githubLoginEnabled===true};await auth(r.user,r.githubRepository);if(!r.user&&!loginOptions.google)status('Đăng nhập Google chưa được cấu hình');const loginParams=new URLSearchParams(location.search),gh=loginParams.get('github_auth'),err=loginParams.get('auth_error');if(gh){status(gh==='unavailable'?'Đăng nhập GitHub chưa sẵn sàng. Bạn vẫn có thể dùng Google.':'Không hoàn tất đăng nhập GitHub hoặc tài khoản chưa được liên kết.');window.history.replaceState(null,'',location.pathname);}if(err){status(err==='denied'?'Tài khoản Google này không được phép truy cập.':'Không hoàn tất đăng nhập Google. Kiểm tra cấu hình và kết nối Cloud.');window.history.replaceState(null,'',location.pathname)}});
