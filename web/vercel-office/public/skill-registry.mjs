// Owner-operated registry UI. No automatic activation, provider calls, polling or local retention.
const $=id=>document.getElementById('sk-'+id);
const el=(tag,text)=>{const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n;};
let owner=null,api=null,generation=0,editing=null;
const roles=['atlas','sofia','leo','noah','oliver','kai','mia','eva','emma','luna','hugo','iris','shared'];
export function clearSkills(){owner=null;generation++;editing=null;$('rows')?.replaceChildren();$('events')?.replaceChildren();$('project')?.replaceChildren();if($('body'))$('body').value='';if($('experience'))$('experience').value='';if($('scope'))$('scope').value='';if($('controls'))$('controls').hidden=true;if($('status'))$('status').textContent='';if($('editor'))$('editor').hidden=true;}
export function bindSkills(id,request){owner=id;api=request;}
const current=epoch=>owner!==null&&epoch===generation;
async function send(action,data={}){const epoch=generation;const result=await api({action:'ai_account_harness_skill_'+action,project_id:$('project').value,...data},()=>current(epoch));return current(epoch)?result:null;}
async function refresh(){
 if(!$('project').value)return;const epoch=generation;$('status').textContent='Đang đọc D1…';
 try{const [r,e]=await Promise.all([send('list'),send('events')]);if(!current(epoch)||!r||!e)return;
  $('rows').replaceChildren();editing=null;$('editor').hidden=true;
  for(const s of r.skills){
   const card=el('article');card.className='panel';card.append(el('h3',s.body.name+' · v'+s.version+' · '+s.status),el('p',s.agent_id+' · '+s.body.description));
   const details=el('details'),summary=el('summary','Xem nội dung, kiểm định và phê duyệt');details.append(summary);
   const pre=el('pre',JSON.stringify(s,null,2));pre.style.whiteSpace='pre-wrap';pre.style.overflowWrap='anywhere';details.append(pre);card.append(details);
   const consent=el('input');consent.type='checkbox';const label=el('label',' Tôi đã đọc đúng nội dung, phiên bản và mã băm này.');label.prepend(consent);card.append(label);
   const transitions={candidate:['validate','Kiểm định bằng fixture ngoại tuyến'],validated:['approve','Phê duyệt phiên bản'],approved:['activate','Kích hoạt'],active:['revoke','Thu hồi']};
   const action=transitions[s.status];if(action){const b=el('button',action[1]);b.type='button';b.disabled=true;consent.onchange=()=>b.disabled=!consent.checked;
    b.onclick=async()=>{b.disabled=true;consent.checked=false;try{const r=await send(action[0],{skill_id:s.skill_id,version:s.version,body_sha256:s.body_sha256,consent:true,expected_owner:owner});if(r)await refresh();}catch(e){$('status').textContent=e.message;}};card.append(b);}
   const edit=el('button','Tạo phiên bản sửa đổi');edit.type='button';edit.onclick=()=>{editing=s;$('body').value=JSON.stringify(s.body,null,2);$('scope').value=s.agent_id;$('editor').hidden=false;$('save-consent').checked=false;$('status').textContent='Bản mới luôn bắt đầu ở Candidate; phiên bản cũ sẽ không được tự chọn.';};card.append(edit);
   const history=el('button','Lịch sử / khôi phục');history.type='button';history.onclick=async()=>{try{const r=await send('history',{skill_id:s.skill_id});if(!r)return;const box=el('div');for(const old of r.versions){const b=el('button','Soạn lại từ v'+old.version+' · '+old.status);b.type='button';b.onclick=()=>{editing=s;$('body').value=JSON.stringify(old.body,null,2);$('scope').value=old.agent_id;$('editor').hidden=false;$('save-consent').checked=false;};box.append(b);}card.append(box);history.disabled=true;}catch(e){$('status').textContent=e.message;}};card.append(history);
   const exportButton=el('button','Xuất SKILL.md');exportButton.type='button';exportButton.onclick=()=>{const text='---\nname: '+s.body.name+'\ndescription: '+JSON.stringify(s.body.description)+'\nmetadata:\n  format: office-declarative-v1\n---\n\n```json\n'+JSON.stringify(s.body,null,2)+'\n```\n';const url=URL.createObjectURL(new Blob([text],{type:'text/markdown'}));const a=el('a');a.href=url;a.download='SKILL.md';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};card.append(exportButton);
   $('rows').append(card);
  }
  if(!r.skills.length)$('rows').append(el('p','Chưa có kỹ năng trong dự án này.'));
  $('events').textContent=JSON.stringify(e.events,null,2);$('status').textContent='Đã đọc dữ liệu thật · tối đa 100 kỹ năng gần ID đầu tiên, 8 phiên bản/kỹ năng, 100 sự kiện hiển thị · không gọi AI.';
 }catch(e){if(current(epoch))$('status').textContent=e.message;}
}
$('open').onclick=async()=>{if(!owner)return;const epoch=generation;$('status').textContent='Đang đọc dự án…';try{const r=await api({action:'list'},()=>current(epoch));if(!current(epoch)||!r)return;$('project').replaceChildren(new Option('Chọn dự án',''),...(r.projects||[]).map(p=>new Option(p.topic||p.id,p.id)));$('controls').hidden=false;$('status').textContent='Chọn dự án để đọc kho kỹ năng.';}catch(e){if(current(epoch))$('status').textContent=e.message;}};
$('project').onchange=()=>{generation++;editing=null;$('editor').hidden=true;$('body').value='';$('save-consent').checked=false;$('rows').replaceChildren();$('events').textContent='';refresh();};$('refresh').onclick=refresh;
for(const role of roles)$('scope').add(new Option(role,role));
$('new').onclick=()=>{editing=null;$('body').value=JSON.stringify({name:'',description:'',preconditions:['Supplied numeric sample'],steps:[{tool:'statistics',method:'descriptive'}],tags:['statistics']},null,2);$('editor').hidden=false;$('save-consent').checked=false;};
$('import').onclick=()=>{try{const text=$('body').value;if(text.startsWith('---')){const match=/```json\n([\s\S]*?)\n```/.exec(text);if(!match)throw Error('Chỉ hỗ trợ SKILL.md thủ tục JSON do ứng dụng xuất.');$('body').value=JSON.stringify(JSON.parse(match[1]),null,2);}else $('body').value=JSON.stringify(JSON.parse(text),null,2);editing=null;$('save-consent').checked=false;$('status').textContent='Đã đọc nội dung nhập; chưa lưu. Mọi bản nhập bắt đầu ở Candidate.';}catch(e){$('status').textContent=e.message;}};
$('save').onclick=async()=>{if(!$('project').value||!$('scope').value||!$('save-consent').checked)return;$('save').disabled=true;try{const body=JSON.parse($('body').value);const r=await send(editing?'revise':'create',{skill_id:editing?.skill_id||crypto.randomUUID(),version:editing?.version||0,agent_id:$('scope').value,body,expected_owner:owner,consent:true});if(r)await refresh();}catch(e){$('status').textContent=e.message;}finally{$('save').disabled=false;}};

$('from-experience').onclick=async()=>{try{const r=await send('from_experience',{memory_id:$('experience').value.trim()});if(!r)return;editing=null;$('body').value=JSON.stringify(r.body,null,2);$('scope').value=r.agent_id;$('editor').hidden=false;$('save-consent').checked=false;$('status').textContent='Đã xác minh lại kinh nghiệm và checkpoint nguồn; ứng viên chưa được lưu.';}catch(e){$('status').textContent=e.message;}};
