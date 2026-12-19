import {bindSkills,clearSkills} from './skill-registry.mjs?v=1';
import {RUNTIME_STATES, stateLabel} from './harness-state.mjs?v=background-pilot-1';
const $ = id => document.getElementById(id);
const el = (tag,text,cls) => {
  const n = document.createElement(tag);
  if (text !== undefined) n.textContent = text;
  if (cls) n.className = cls;
  return n;
};
const PAGE = 6;
// Keep the full warning on the checkpoint; the native select needs a short label.
const filterLabel = state => state === 'retryable_error' ? 'Cần kiểm tra' : stateLabel(state);
const REVIEW = new Set(['waiting_approval','retryable_error','failed']);
const EXPERIENCE_STATES = new Set(['completed','failed','retryable_error']);
const FIELD_LABELS = [['prompt_tokens','Token đầu vào'],['completion_tokens','Token đầu ra'],['total_tokens','Tổng token']];
const BUDGET_FIELDS = [['workflow_tasks_max','bước mỗi quy trình'],['parallel_max','bước song song'],['checkpoint_bytes_max','byte mỗi checkpoint']];
const digits = new Intl.NumberFormat('vi-VN');
const date = new Intl.DateTimeFormat('vi-VN',{dateStyle:'short',timeStyle:'short'});
const showDate = value => {
  const d = Number.isFinite(value) ? new Date(value * 1000) : null;
  return d && Number.isFinite(d.getTime()) ? date.format(d) : '';
};
const initially = s => String(s).slice(0,2).toLocaleUpperCase('vi-VN');
const fold = s => String(s??'').toLocaleLowerCase('vi-VN').normalize('NFD').replace(/\p{M}/gu,'').replace(/đ/g,'d').trim();
const display = (value, empty = 'Chưa ghi nhận') =>
  typeof value === 'string' && value.trim() ? value : (Number.isFinite(value) ? digits.format(value) : empty);
const experiencePanel = $('experience');
let snapshot = null, selected = 'atlas', page = 1, loading = false, loadGeneration = 0, experience = null, experienceEpoch = 0;

function clearExperience() {
  experience = null;
  experienceEpoch++;
  experiencePanel.hidden = true;
  $('experience-slot').append(experiencePanel);
  $('experience-preview').textContent = '';
  $('experience-preview').hidden = true;
  $('experience-status').textContent = '';
  $('experience-consent').checked = false;
  $('experience-consent').disabled = true;
  $('experience-save').disabled = true;
}
async function api(body,current = () => true){const r=await fetch('/api/cloud',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});let d;try{d=await r.json();if(!d||typeof d!=='object'||Array.isArray(d))throw Error('Invalid response')}catch{if(!current())return null;if([401,403].includes(r.status)){clear();$('auth').hidden=false;$('status').textContent='Cần đăng nhập';throw Error('Cần đăng nhập')}throw Error('Máy chủ chưa trả dữ liệu hợp lệ.')}if(!current())return null;if(!r.ok){if([401,403].includes(r.status)){clear();$('auth').hidden=false;$('status').textContent=d.error||'Cần đăng nhập';}throw Error(d.error||'Không đọc được dữ liệu');}return d;}

async function prepareExperience(t, host) {
  clearExperience();
  const epoch = experienceEpoch, owner = snapshot.owner_id;
  host.append(experiencePanel);
  experiencePanel.hidden = false;
  $('experience-title').focus();
  $('experience-status').textContent = 'Đang xác minh checkpoint; chưa lưu.';
  try {
    const receipt = await api({action:'ai_account_harness_experience_preview',workflow_id:t.workflow_id,task_id:t.task_id},()=>epoch === experienceEpoch);
    if (!receipt || epoch !== experienceEpoch || snapshot?.owner_id !== owner) return;
    experience = {receipt,owner,workflow_id:t.workflow_id,task_id:t.task_id};
    $('experience-preview').textContent = JSON.stringify(receipt,null,2);
    $('experience-preview').hidden = false;
    $('experience-consent').disabled = false;
    $('experience-status').textContent = 'Chưa lưu. Hãy đọc bản ghi chính xác bên dưới trước khi xác nhận.';
  } catch (e) {
    if (epoch === experienceEpoch) $('experience-status').textContent = e.message;
  }
}
$('experience-consent').onchange = () => {
  $('experience-save').disabled = !experience || !$('experience-consent').checked;
};
$('experience-save').onclick = async () => {
  if (!experience || !$('experience-consent').checked) return;
  const chosen = experience, epoch = experienceEpoch;
  $('experience-save').disabled = true;
  $('experience-consent').disabled = true;
  $('experience-consent').checked = false;
  try {
    const saved = await api({action:'ai_account_harness_experience_save',workflow_id:chosen.workflow_id,task_id:chosen.task_id,record_sha256:chosen.receipt.record_sha256,expected_owner:chosen.owner,consent:true},()=>epoch === experienceEpoch);
    if (!saved || epoch !== experienceEpoch) return;
    $('experience-status').textContent = (saved.deduplicated ? 'Đã có bản ghi này; không tạo trùng.' : 'Đã lưu đúng nhân sự và dự án nguồn.')+' Mã bộ nhớ: '+saved.memory_id+' · Chọn mã này trong mục Ghi nhớ của Harness để dùng lại.';
    experience = null;
  } catch (e) {
    if (epoch === experienceEpoch) {
      $('experience-status').textContent = e.message;
      $('experience-consent').disabled = false;
    }
  }
};

const EVENT_TITLES = new Map([
  ['task.created','Đã tạo bước'],['task.started','Đã bắt đầu'],['task.completed','Đã hoàn tất bước'],
  ['task.failed','Bước gặp lỗi'],['task.blocked','Bước đang bị giữ'],['approval.granted','Đã ghi nhận quyền chạy'],
  ['agent.delegated','Đã thêm bước bàn giao'],['agent.handoff','Đã ghi nhận bàn giao'],
  ['provider.rate_limited','Nhà cung cấp giới hạn lượt gọi'],['quota.exhausted','Đã hết hạn mức'],
  ['evidence.missing','Thiếu bằng chứng'],['review.failed','Kết quả cần rà soát'],
  ['workflow.completed','Đã hoàn tất quy trình'],['experience.created','Đã ghi kinh nghiệm'],
]);
const ADVICE_LABELS = new Map([
  ['finish','Quy trình đã hoàn tất.'],['pause','Xem bước bị giữ hoặc lỗi trước khi tiếp tục.'],
  ['evaluate_result','Chờ kết quả của bước đang chạy.'],
  ['propose_plan_update','Cân nhắc bổ sung bằng chứng.'],
  ['request_approval','Kiểm tra bước tiếp theo và duyệt nếu phù hợp.'],
]);
let journal = [], journalPage = 1;
function renderJournal(){
  const pages=Math.max(1,Math.ceil(journal.length/PAGE));
  const first=(journalPage-1)*PAGE, list=$('cm-events');
  list.start=first+1;
  list.replaceChildren(...journal.slice(first,first+PAGE).map(event=>{
    const row=el('li'), head=el('header'), time=showDate(event.timestamp);
    head.append(el('strong',EVENT_TITLES.get(event.kind)||'Sự kiện đã ghi'));
    if(time){
      const stamp=el('time',time,'muted');
      stamp.dateTime=new Date(event.timestamp*1000).toISOString();head.append(stamp);
    }
    row.append(head);
    const agent=snapshot?.profiles.find(p=>p.agent_id===event.payload?.agent_id);
    const summary=[event.task_id && 'Bước '+event.task_id,agent?.name].filter(Boolean).join(' · ');
    if(summary)row.append(el('p',summary,'muted'));
    row.append(foldout('Chi tiết sự kiện',el('pre',JSON.stringify(event,null,2))));
    return row;
  }));
  $('cm-event-pages').hidden=pages===1;
  $('cm-event-page').textContent=pages===1?'':'Trang '+journalPage+'/'+pages;
  $('cm-event-prev').disabled=journalPage<=1;
  $('cm-event-next').disabled=journalPage>=pages;
}
function resetJournal(message=''){
  journal=[];journalPage=1;renderJournal();$('cm-event-status').textContent=message;
  $('cm-actions').replaceChildren();$('cm-recommendations').hidden=true;
}
function turnJournal(delta,previous,next){
  if(previous.disabled)return;
  journalPage+=delta;renderJournal();
  if(previous.disabled)next.focus();
}
$('cm-event-prev').onclick=()=>turnJournal(-1,$('cm-event-prev'),$('cm-event-next'));
$('cm-event-next').onclick=()=>turnJournal(1,$('cm-event-next'),$('cm-event-prev'));

let communication = null, communicationEpoch = 0, communicationBusy = false;
function clearCommunication() {
  communicationEpoch++; communication = null; communicationBusy = false;
  $('cm-controls').hidden = true; $('cm-status').textContent = '';
  for (const id of ['cm-workflow','cm-sessions','cm-inbox','dg-source','dg-receiver','dg-tool']) $(id).replaceChildren();
  resetJournal();
  $('dg-parameters').value = ''; $('dg-reason').value = ''; $('dg-consent').checked = false; $('dg-save').disabled = true;
}
const commCall = (action,fields,valid) => api({action:'ai_account_harness_'+action,...fields},valid);
function delegationControls(){
  $('dg-save').disabled = communicationBusy || !communication || !$('dg-consent').checked || !$('dg-source').value || !$('dg-receiver').value || !$('dg-tool').value || !$('dg-reason').value.trim();
}
function receiverTools(){
  $('dg-tool').replaceChildren(new Option('Chọn công cụ',''),...(snapshot?.tools||[]).filter(t=>t.roles?.includes($('dg-receiver').value)&&t.available).map(t=>new Option(t.tool_id,t.tool_id)));
  $('dg-consent').checked=false;delegationControls();
}
async function readCommunication(){
  if(communicationBusy||!snapshot||!$('cm-workflow').value)return;
  const epoch=++communicationEpoch,owner=snapshot.owner_id,role=selected,workflow_id=$('cm-workflow').value;
  const valid=()=>epoch===communicationEpoch&&snapshot?.owner_id===owner&&selected===role;
  communication=null;communicationBusy=true;delegationControls();resetJournal('Đang đọc nhật ký…');$('cm-status').textContent='Đang đọc phiên và nhật ký D1…';
  try{
    const results=await Promise.allSettled([commCall('sessions',{workflow_id,agent_id:role},valid),commCall('events',{workflow_id},valid)]);
    if(!valid())return;
    if(results[0].status!=='fulfilled'||!results[0].value)throw results[0].reason||Error('Không đọc được phiên');
    communication=results[0].value;
    const sessions=communication.sessions||[],inbox=communication.inbox||[];
    $('cm-sessions').replaceChildren(...sessions.map(row=>{
      const box=el('div');box.append(el('h3',row.agent_id),el('p','Phiên: '+row.session_id,'muted'));
      for(const task of row.tasks)box.append(el('p',task.task_id+' · '+stateLabel(task.state)+' · v'+task.version));
      return box;
    }));
    $('cm-inbox').replaceChildren(el('h3','Hộp nhận checkpoint · '+inbox.length));
    for(const m of inbox){const body=el('pre',JSON.stringify(m,null,2));body.style.whiteSpace='pre-wrap';body.style.overflowWrap='anywhere';$('cm-inbox').append(foldout(m.sender+' → '+m.receiver+' · '+m.source_task_id+' → '+m.task_id,body));}
    $('dg-source').replaceChildren(new Option('Chọn bước gửi',''),...sessions.flatMap(s=>s.tasks).map(t=>new Option(t.task_id,t.task_id)));
    $('dg-receiver').replaceChildren(new Option('Chọn nhân sự',''),...snapshot.profiles.filter(p=>p.agent_id!==role).map(p=>new Option(p.name,p.agent_id)));receiverTools();
    const report=results[1].status==='fulfilled'?results[1].value:null;
    if(report?.schema==='office.runtime-events.v1'&&Array.isArray(report.events)){
      journal=report.events.filter(event=>event&&typeof event.kind==='string').slice(0,200);
      renderJournal();
      $('cm-event-status').textContent=journal.length?
        'Đã đọc '+digits.format(journal.length)+' sự kiện, mới nhất trước.':'Chưa có sự kiện đã ghi trong quy trình này.';
      const suggestions=new Set(journal.map(e=>({
        'evidence.missing':'Có checkpoint thiếu bằng chứng: chuẩn bị truy vấn bổ sung trong Harness.',
        'review.failed':'Có kết quả rà soát cần kiểm tra trước khi xuất bản.',
        'provider.rate_limited':'Provider chạm hạn mức: kiểm tra quota, không tự gọi lại.',
        'quota.exhausted':'Hạn mức đã hết: giữ bước và chờ quyền hoặc quota hợp lệ.',
        'task.failed':'Có bước lỗi: đọc checkpoint trước khi quyết định phục hồi.',
        'task.completed':'Checkpoint mới có thể được đề xuất thành kinh nghiệm; cần xác minh riêng.',
        'skill.revoked':'Kỹ năng đã thu hồi: dữ liệu chuẩn bị cũ phải được xem lại.',
      })[e.kind]).filter(Boolean));
      for(const text of suggestions)$('cm-actions').append(el('li',text));
      const advice=ADVICE_LABELS.get(report.automation?.next_action);
      if(advice)$('cm-actions').append(el('li',advice+' Gợi ý này không cấp quyền chạy.'));
      $('cm-recommendations').hidden=!$('cm-actions').childElementCount;
    }else resetJournal(results[1].reason?.message||'Nhật ký chưa khả dụng.');
    $('cm-status').textContent='Đã đọc '+sessions.length+' phiên của '+role+' và '+inbox.length+' bàn giao từ các bước phụ thuộc. Không gọi AI hoặc phát lại tác vụ.';
  }catch(e){if(valid()){resetJournal();$('cm-status').textContent=e.message;}}
  finally{if(valid()){communicationBusy=false;delegationControls();}}
}
$('cm-open').onclick=async()=>{
  if(!snapshot||communicationBusy)return;
  const epoch=++communicationEpoch,owner=snapshot.owner_id;
  const valid=()=>epoch===communicationEpoch&&snapshot?.owner_id===owner;
  communicationBusy=true;$('cm-status').textContent='Đang đọc quy trình đã lưu…';
  try{const r=await commCall('list',{},valid);if(!valid()||!r)return;
    $('cm-workflow').replaceChildren(new Option('Chọn quy trình',''),...r.workflows.map(w=>new Option(w.goal,w.workflow_id)));
    $('cm-controls').hidden=false;$('cm-status').textContent='Chọn quy trình và đọc phiên của nhân sự đang xem.';
  }catch(e){if(valid())$('cm-status').textContent=e.message;}finally{if(valid())communicationBusy=false;}
};
$('cm-read').onclick=readCommunication;
$('cm-workflow').onchange=()=>{communication=null;communicationEpoch++;communicationBusy=false;$('cm-sessions').replaceChildren();$('cm-inbox').replaceChildren();resetJournal();$('dg-consent').checked=false;delegationControls();};
for(const id of ['dg-source','dg-tool','dg-parameters','dg-reason'])$(id).addEventListener('input',()=>{$('dg-consent').checked=false;delegationControls();});
$('dg-receiver').onchange=receiverTools;$('dg-consent').onchange=delegationControls;
$('dg-save').onclick=async()=>{
  if($('dg-save').disabled||!communication||!snapshot)return;
  const epoch=communicationEpoch,owner=snapshot.owner_id,role=selected;
  const valid=()=>epoch===communicationEpoch&&snapshot?.owner_id===owner&&selected===role;
  let parameters;try{parameters=JSON.parse($('dg-parameters').value);}catch{$('cm-status').textContent='Tham số JSON chưa hợp lệ.';return;}
  communicationBusy=true;delegationControls();
  const fields={workflow_id:communication.workflow_id,version:communication.workflow_version,revision_id:crypto.randomUUID(),sender:role,receiver:$('dg-receiver').value,source_task_id:$('dg-source').value,tool:$('dg-tool').value,parameters,reason:$('dg-reason').value,expected_owner:owner,consent:true,free:true};
  $('dg-consent').checked=false;
  try{const r=await commCall('delegate',fields,valid);if(!valid()||!r)return;
    communicationBusy=false;await readCommunication();
    if(snapshot?.owner_id===owner&&selected===role&&$('cm-workflow').value===fields.workflow_id)$('cm-status').textContent='Đã thêm bước '+r.receipt.task_id+'. Mở Harness để xem dữ liệu và duyệt chạy. Bước chưa thực thi.';
  }catch(e){if(valid())$('cm-status').textContent=e.message;}finally{if(epoch===communicationEpoch){communicationBusy=false;delegationControls();}}
};

function clear() {
  clearCommunication();
  clearSkills();
  clearExperience();
  snapshot = null;
  $('workspace').hidden = true;
  for (const id of ['roster','agent-select','profile','tasks','metrics']) $(id).replaceChildren();
  for (const id of ['agent-name','agent-mark','agent-role','task-count','roster-count']) $(id).textContent = '';
  $('task-pages').hidden = true;
}
function chooseAgent(id) {
  if (!snapshot?.profiles.some(p => p.agent_id === id)) return;
  clearCommunication();
  selected = id;
  page = 1;
  render();
  $('agent-name').focus();
}
function renderRoster() {
  const query = fold($('filter').value);
  const records = snapshot.profiles.filter(p => fold(p.name+' '+p.role).includes(query));
  $('roster-count').textContent = digits.format(records.length);
  $('roster-empty').hidden = records.length > 0;
  $('roster').replaceChildren(...records.map(p => {
    const b = el('button',undefined,'roster-button');
    b.type = 'button';
    b.setAttribute('aria-pressed',String(selected === p.agent_id));
    const text = el('span');
    text.append(el('strong',p.name),el('small',p.role));
    const mark = el('span',initially(p.name),'avatar');
    mark.setAttribute('aria-hidden','true');
    b.append(mark,text);
    b.onclick = () => chooseAgent(p.agent_id);
    return b;
  }));
  $('agent-select').replaceChildren(new Option('Chọn nhân sự…',''),...records.map(p=>new Option(p.name+' · '+p.role,p.agent_id)));
  $('agent-select').value = records.some(p=>p.agent_id===selected) ? selected : '';
  $('agent-select').disabled = !records.length;
}
function fact(list,label,value) {
  const block = el('div',undefined,'fact');
  block.append(el('dt',label),el('dd',value));
  list.append(block);
}
function foldout(label, body, open = false) {
  const block = el('details',undefined,'foldout');
  block.open = open;
  block.append(el('summary',label),body);
  return block;
}
function renderProfile(p) {
  $('agent-mark').textContent = initially(p.name);
  $('agent-name').textContent = p.name;
  $('agent-role').textContent = p.role;
  const policy = el('dl',undefined,'facts');
  const budget = BUDGET_FIELDS.flatMap(([key,label]) => Number.isFinite(p.resource_budget?.[key]) ? [digits.format(p.resource_budget[key])+' '+label] : []);
  fact(policy,'Bộ nhớ','Đúng dự án, nhân sự và phiên. Chọn rõ mã bộ nhớ trước khi gửi.');
  fact(policy,'Ngữ cảnh',display(p.context_policy?.focus));
  fact(policy,'Ngân sách',budget.length ? budget.join(' · ') : 'Chưa ghi nhận');
  fact(policy,'Model','Hạn mức theo cấu hình đã duyệt trên máy chủ; giữ Free Only.');
  fact(policy,'Thực thi mã','Terminal và mã tùy ý bị khóa.');
  fact(policy,'Đánh giá','Checkpoint hoàn thành không xác nhận dữ kiện đúng. Bản nháp vẫn cần duyệt.');
  const tools = el('div');
  const list = el('ul',undefined,'tools');
  const permissions = p.tool_permissions ?? [];
  for (const id of permissions) {
    const tool = snapshot.tools?.find(t => t.tool_id === id);
    const item = el('li',undefined,'tool');
    item.append(el('span',id),el('span',tool?.available ? 'Đã cấu hình' : 'Chưa bật','tool-state'));
    list.append(item);
  }
  tools.append(permissions.length ? list : el('p','Không có công cụ trong hồ sơ này.'));
  tools.append(el('p','Đã cấu hình không có nghĩa là đã gọi thành công. Mỗi lần dùng vẫn cần đúng quyền, phê duyệt và hạn mức.','muted'));
  $('profile').replaceChildren(el('p',p.responsibility,'responsibility'),foldout('Quyền công cụ · '+digits.format(permissions.length),tools),foldout('Ngữ cảnh, bộ nhớ và giới hạn',policy));
}

function renderTask(t) {
  const article = el('article',undefined,'task');
  const details = el('details');
  const summary = el('summary',undefined,'task-summary');
  const primary = el('span',undefined,'task-primary');
  const meta = [];
  if (typeof t.task_id === 'string' && t.task_id) meta.push('Bước '+t.task_id);
  const total = t.usage?.total_tokens;
  if (Number.isFinite(total)) meta.push(digits.format(total)+' token');
  if (showDate(t.timestamp)) meta.push(showDate(t.timestamp));
  primary.append(el('strong',display(t.goal,'Bước không có tiêu đề')));
  if (meta.length) primary.append(el('small',meta.join(' · ')));
  const status = el('span',stateLabel(t.state),'badge');
  status.dataset.tone = t.state === 'completed' ? 'good' : REVIEW.has(t.state) ? 'review' : 'neutral';
  summary.append(primary,status);
  const body = el('div',undefined,'task-body');
  const facts = el('dl',undefined,'facts task-facts');
  fact(facts,'Mã bước',display(t.task_id));
  fact(facts,'Quy trình',display(t.workflow_id));
  fact(facts,'Phiên bản checkpoint',display(t.version));
  fact(facts,'Thời điểm ghi nhận',showDate(t.timestamp)||'Chưa ghi nhận');
  fact(facts,'Công cụ',display(t.tool));
  if (t.kind === 'model') {
    fact(facts,'Model trong bản ghi',display(t.model));
  }
  body.append(facts);
  if (t.kind === 'model' && typeof t.model === 'string' && t.model.trim()) {
    body.append(el('small','Tên model có thể lấy từ cấu hình hoặc kết quả đã lưu; không xác nhận AI đã chạy.','muted model-source-note'));
  }
  const usage = el('dl',undefined,'facts usage-facts');
  const values = FIELD_LABELS.map(([key,label],i)=>[label,t.usage?.[key]??(i<2?t.usage?.[['input_tokens','output_tokens'][i]]:undefined)]);
  for (const [label,value] of values) fact(usage,label,display(value));
  body.append(el('h4','Mức sử dụng',undefined),usage);
  if (t.error_code) {
    const error = el('div',undefined,'task-error');
    error.append(el('strong','Chẩn đoán'),el('code',t.error_code));
    body.append(error);
  }
  if (EXPERIENCE_STATES.has(t.state) && snapshot.learning?.experience_engine !== 'disabled') {
    const b = el('button','Đề xuất kinh nghiệm từ checkpoint','quiet');
    b.type = 'button';
    b.setAttribute('aria-controls','experience');
    b.onclick = () => prepareExperience(t,body);
    body.append(b);
  }
  details.addEventListener('toggle',()=>{
    if (!details.open && body.contains(experiencePanel)) clearExperience();
  });
  details.append(summary,body);
  article.append(details);
  return article;
}
function renderTasks(focus = false) {
  clearExperience();
  const query = fold($('task-search').value), state = $('state').value;
  const assigned = snapshot.tasks.filter(t=>t.agent_id === selected);
  const rows = assigned.filter(t=>(!state||t.state===state)&&fold([t.goal,t.task_id,t.workflow_id].join(' ')).includes(query));
  const pages = Math.max(1,Math.ceil(rows.length/PAGE));
  page = Math.min(pages,Math.max(1,page));
  const offset = (page-1)*PAGE, visible = rows.slice(offset,offset+PAGE);
  $('task-count').textContent = rows.length
    ? (pages>1 ? digits.format(offset+1)+'–'+digits.format(offset+visible.length)+' / ' : '')+digits.format(rows.length)+' bước'
    : '';
  $('tasks').replaceChildren(...(visible.length ? visible.map(renderTask) : [el('p',assigned.length ? 'Không có bước phù hợp với bộ lọc.' : 'Chưa có bước nào được ghi nhận cho nhân sự này trong phạm vi đang xem.','empty')]));
  $('task-pages').hidden = pages<=1;
  $('task-page').textContent = 'Trang '+page+'/'+pages;
  $('prev-task').disabled = page<=1;
  $('next-task').disabled = page>=pages;
  if (focus) $('tasks').querySelector('summary')?.focus();
}
function render() {
  const p = snapshot.profiles.find(p=>p.agent_id===selected);
  if (!p) return;
  renderRoster();
  renderProfile(p);
  renderTasks();
}
async function load() {
  if (loading) return;
  loading = true;
  const generation = ++loadGeneration;
  $('refresh').disabled = true;
  $('auth').hidden = true;
  clear();
  $('status').textContent = 'Đang đọc hồ sơ và checkpoint từ máy chủ…';
  try {
    const data = await api({action:'ai_account_harness_intelligence'},()=>generation === loadGeneration);
    if (!data || generation !== loadGeneration) return;
    if (data.schema !== 'office.agent-intelligence.v1' || data.profiles?.length !== 12 || !Array.isArray(data.tasks)) throw Error('Dữ liệu không gian nhân sự không hợp lệ.');
    snapshot = data;
    bindSkills(data.owner_id,api);
    const metrics = [
      ['Nhân sự',data.profiles.length,'Hồ sơ do máy chủ quản lý'],
      ['Bước đã lưu',data.tasks.length,'Trong phạm vi lịch sử đang xem'],
      ['Bước cần chú ý',data.tasks.filter(t=>REVIEW.has(t.state)).length,'Chờ duyệt, thất bại hoặc chưa rõ kết quả']
    ];
    for (const [label,value,scope] of metrics) {
      const m = el('div',undefined,'metric');
      m.append(el('span',label),el('strong',digits.format(value)),el('small',scope));
      $('metrics').append(m);
    }
    render();
    $('workspace').hidden = false;
    const updated = showDate(data.as_of);
    $('status').textContent = updated ? 'Dữ liệu đã đọc lúc '+updated+' · Không gọi AI' : 'Đã đọc dữ liệu · Không gọi AI';
  } catch (e) {
    if (generation !== loadGeneration) return;
    clear();
    $('status').textContent = e.message || 'Không kết nối được.';
  } finally {
    if (generation === loadGeneration) { loading = false; $('refresh').disabled = false; }
  }
}
$('filter').oninput = () => { if (snapshot) renderRoster(); };
$('agent-select').onchange = e => chooseAgent(e.currentTarget.value);
for (const s of RUNTIME_STATES) if (s !== 'idle') $('state').add(new Option(filterLabel(s),s));
$('task-search').oninput = $('state').onchange = () => { if (snapshot) { page=1; renderTasks(); } };
$('prev-task').onclick = () => { page--; renderTasks(true); };
$('next-task').onclick = () => { page++; renderTasks(true); };
$('refresh').onclick = load;
// No polling, background jobs, local copies of private data or automatic execution.
window.addEventListener('pagehide',()=>{loadGeneration++;loading=false;clear();});
window.addEventListener('pageshow',event=>{ if (event.persisted) load(); });
load();
