// Account-bound configuration. No browser key persistence, no auto-save.
const people=[['Atlas','Giám đốc'],['Sofia','Nghiên cứu'],['Leo','Xử lý dữ liệu'],['Oliver','Trích dẫn'],['Mia','Viết nội dung'],['Noah','Phân tích'],['Eva','Kiểm chứng'],['Kai','Xác minh nguồn'],['Emma','Biên tập'],['Luna','Định dạng'],['Hugo','Kiểm định'],['Iris','Xuất bản']];
const legacy=['Groq','Google Gemini','OpenRouter Free'];
const providers=[...legacy,'Cloudflare Workers AI','Cohere','SambaNova','Z.ai','Mistral AI','NVIDIA NIM'];
const hints={'Groq':'openai/gpt-oss-120b','Google Gemini':'Nhập model được cấp quyền trong AI Studio','OpenRouter Free':'openrouter/free hoặc model :free','Cloudflare Workers AI':'ACCOUNT_ID/@cf/openai/gpt-oss-20b','Cohere':'Model Command được cấp quyền (thử nghiệm)','SambaNova':'Model ID từ SambaCloud','Z.ai':'glm-4.7-flash','Mistral AI':'Model ID (chỉ entitlement đã xác minh)','NVIDIA NIM':'Model ID tại build.nvidia.com (thử nghiệm)'};
let availableProviders=new Set(legacy),taskProviders=new Set(legacy);
function providerHint(n){$(n+'-model').placeholder=hints[$(n+'-provider').value]||'Nhập tên model';}
const $=id=>document.getElementById(id),form=$('settings-form'),names=['primary','fallback'];
// Route vertical wheel gestures over the roster and selected-person header to the document.
// Keep native pinch zoom, horizontal gestures, form controls and all click handlers intact.
function routePersonWheel(event){
 if(event.defaultPrevented||!event.cancelable||event.ctrlKey||event.shiftKey||!event.deltaY||Math.abs(event.deltaX)>Math.abs(event.deltaY))return;
 if(!event.target.closest?.('.settings-people,.person-heading')||event.target.closest?.('select,textarea'))return;
 const page=document.scrollingElement;
 if(!page||page.scrollHeight<=page.clientHeight)return;
 const unit=event.deltaMode===1?16:event.deltaMode===2?page.clientHeight:1;
 event.preventDefault();
 page.scrollBy({top:event.deltaY*unit,behavior:'instant'});
}
document.addEventListener('wheel',routePersonWheel,{capture:true,passive:false});
const role=i=>people[i][0].toLowerCase(),empty=()=>({revision:0,primary:null,fallback:null,auto:false});
let selected=0,cfg=people.map(empty),enabled=false,busy=false,simulated=false,owner=null;
const clearKeys=()=>{for(const n of names)$(n+'-api-key').value='';$('vault-confirm').checked=false;};
const notify=()=>form.dispatchEvent(new Event('office-vault-change'));
const searchKey=text=>text.toLocaleLowerCase('vi').normalize('NFD').replace(/\p{M}/gu,'').replace(/đ/g,'d');
const missingGuide={auth:'Đăng nhập Google để lưu',denied:'Tài khoản chưa được cấp quyền',locked:'Kho API chưa được kích hoạt',error:'Hãy kiểm tra lại kết nối',pending:'Đang xác minh tài khoản'};
function status(message,state='pending',code=''){
 const labels={pending:'Đang kiểm tra',ready:'Sẵn sàng',locked:'Chưa kích hoạt',auth:'Cần đăng nhập',denied:'Chưa cấp quyền',error:'Mất kết nối'};
 $('vault-card').dataset.state=state;$('vault-status').dataset.state=state;$('vault-status').textContent=message;
 $('vault-badge').textContent=labels[state]||labels.error;
 $('vault-login').hidden=state!=='auth'&&state!=='denied';
 $('vault-config').hidden=code!=='VAULT_DISABLED';
 $('vault-details').hidden=!code;$('vault-details').open=false;
 $('vault-technical').textContent=code==='VAULT_DISABLED'?'VAULT_DISABLED · OFFICE_AI_VAULT_ENABLED = 1 · Production · Redeploy':code;
}
function reusableKey(n){
 const saved=cfg[selected][n],provider=$(n+'-provider').value,model=$(n+'-model').value.trim();
 if(saved?.has_key!==true||!provider||saved.provider!==provider)return false;
 if(provider!=='Cloudflare Workers AI')return true;
 const account=/^([a-f0-9]{32})\//.exec(model)?.[1];
 return !!account&&account===saved.model.split('/')[0];
}
function keyHint(n){
 const saved=cfg[selected][n],provider=$(n+'-provider').value,model=$(n+'-model').value.trim(),key=$(n+'-api-key'),note=$(n+'-key-status');
 if(reusableKey(n)){
  key.placeholder='Để trống để giữ API Key đã lưu';
  note.textContent='Đã lưu khóa · '+(saved.model!==model?'Dùng lại khóa cho model mới; xác nhận Free Only và lưu':saved.approved_until>Date.now()/1000?'duyệt đến '+new Date(saved.approved_until*1000).toLocaleDateString('vi-VN'):'phê duyệt đã hết hạn');
 }else{
  key.placeholder='Nhập khóa API mới';
  note.textContent=saved?.has_key&&provider?'Không dùng lại khóa khi đổi nhà cung cấp hoặc Account ID Cloudflare':n==='fallback'?'Không bắt buộc · chưa lưu khóa':'Chưa lưu khóa';
 }
}
function controls(){
 form.dataset.vaultBusy=busy?'1':'0';$('vault-retry').disabled=busy;
 for(const n of names){$(n+'-provider').disabled=!enabled||busy;$(n+'-model').disabled=!enabled||busy||!$(n+'-provider').value;$(n+'-api-key').disabled=!enabled||busy||!$(n+'-provider').value;keyHint(n);}
 const hasBackup=!!$('fallback-provider').value;if(!hasBackup)$('auto').checked=false;
 $('auto').disabled=!enabled||busy||!hasBackup;$('free').checked=true;$('free').disabled=true;
 $('vault-confirm').disabled=!enabled||busy;$('vault-save').disabled=!enabled||busy||!$('vault-confirm').checked;
 $('vault-remove').disabled=!enabled||busy||!cfg[selected].primary;$('export').disabled=!enabled||busy;
}
async function api(data){
 const response=await fetch('./api/cloud',{method:'POST',credentials:'same-origin',cache:'no-store',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 const j=await response.json();if(!response.ok){const error=Error(j.error||'Kho API chưa sẵn sàng');error.status=response.status;throw error}return j;
}
function counts(){
 const valid=s=>s?.has_key===true&&s.approved_until>Date.now()/1000;
 const count=enabled?cfg.flatMap(c=>[c.primary,c.fallback]).filter(valid).length:'—';
 $('count').replaceChildren(document.createTextNode(String(count)),Object.assign(document.createElement('span'),{textContent:'/24'}));
 for(const b of $('people').querySelectorAll('button')){
  const c=cfg[Number(b.dataset.index)],slots=[c.primary,c.fallback],ready=slots.filter(valid).length,chip=b.querySelector('.person-ready');
  chip.textContent=!enabled?'':ready?ready+'/2':slots.some(x=>x?.has_key===true)?'Hết hạn':'Chưa lưu';
  chip.dataset.state=ready?'ready':'inactive';
 }
}
function list(){
 const query=searchKey($('search').value.trim()),fragment=document.createDocumentFragment();
 let matches=0;
 people.forEach(([name,r],index)=>{
  if(!searchKey([name,r].join(' ')).includes(query))return;
  matches+=1;
  const b=document.createElement('button');b.type='button';b.className='person-button';b.dataset.index=String(index);b.disabled=busy;b.setAttribute('aria-pressed',String(index===selected));
  const initials=document.createElement('span');initials.className='person-initials';initials.textContent=name.slice(0,2).toUpperCase();
  const label=document.createElement('span');label.className='person-label';label.append(Object.assign(document.createElement('strong'),{textContent:name}),Object.assign(document.createElement('small'),{textContent:r}));
  const ready=document.createElement('span');ready.className='person-ready';b.append(initials,label,ready);
  b.onclick=()=>{if(busy)return;selected=index;simulated=false;render();notify()};fragment.append(b);
 });
 if(!matches)fragment.append(Object.assign(document.createElement('p'),{className:'no-people',textContent:'Không tìm thấy nhân sự. Thử tên hoặc vai trò khác.'}));
 $('people-caption').textContent=matches+' / '+people.length+' nhân sự';
 $('people').replaceChildren(fragment);counts();
}
function simulation(){
 const c=cfg[selected],s=simulated?(c.auto?c.fallback:null):c.primary;
 $('test-result').textContent=simulated?(s?'Mô phỏng: '+s.provider+' · '+s.model:'Chưa có dự phòng đã lưu.'):'Chỉ mô phỏng cấu hình đã lưu, không gọi API.';
 $('simulate').textContent=simulated?'Đặt lại mô phỏng':'Mô phỏng hết hạn mức';
}
function render(){
 clearKeys();form.dataset.vaultDirty='0';const [name,r]=people[selected],c=cfg[selected];
 $('person-name').textContent=name;$('person-role').textContent=r;$('person-avatar').textContent=name.slice(0,2).toUpperCase();
 for(const n of names){
  const el=$(n+'-provider');el.replaceChildren(new Option(n==='fallback'?'Không dùng dự phòng':'Chọn nhà cung cấp',''));for(const p of providers){const active=availableProviders.has(p),option=new Option(p+(active?(taskProviders.has(p)?'':' · chỉ kiểm tra mẫu'):' · chưa bật'),p);option.disabled=!active;el.add(option);}
  el.value=c[n]?.provider||'';providerHint(n);$(n+'-model').value=c[n]?.model||'';$(n+'-connection').value=el.value?'vault-'+role(selected)+'-'+n:'';
  keyHint(n);
 }
 $('auto').checked=c.auto;$('fallback-details').open=!!c.fallback;
 $('save-status').textContent=enabled?'Lưu cho '+name+' trên Cloud':(missingGuide[$('vault-card').dataset.state]||missingGuide.pending);
 list();controls();simulation();
}
async function load(){
 if(busy)return;
 busy=true;enabled=false;owner=null;availableProviders=new Set(legacy);taskProviders=new Set(legacy);cfg=people.map(empty);render();status('Đang kiểm tra phiên Google và trạng thái kho…');
 try{
  const j=await api({action:'ai_account_vault_list'});
  if(j.enabled!==true){status('Phiên hợp lệ, nhưng kho API chưa bật trên máy chủ. Kiểm tra cấu hình Vercel rồi tải lại.','locked','VAULT_DISABLED');return}
  if(!Array.isArray(j.roles))throw Error('Dữ liệu kho khóa không hợp lệ');
  for(const r of j.roles){const i=people.findIndex((_,i)=>role(i)===r.role);if(i<0||!Number.isSafeInteger(r.revision)||r.revision<1)throw Error('Dữ liệu kho khóa không hợp lệ');cfg[i]=r}
  if(typeof j.owner_id!=='string'||!j.owner_id)throw Error('Không xác minh được tài khoản');
  owner=j.owner_id;taskProviders=new Set((Array.isArray(j.providers)?j.providers:legacy).filter(p=>providers.includes(p)));availableProviders=new Set([...taskProviders,...(Array.isArray(j.testProviders)?j.testProviders:[]).filter(p=>providers.includes(p))]);enabled=true;status('Đã xác minh phiên và mở kho. Kết nối chỉ dùng được sau khi cấu hình và xác nhận Free Only.','ready');
 }catch(e){cfg=people.map(empty);if(e.status===401)status('Đăng nhập Google để mở kho API bảo mật.','auth','HTTP 401');else if(e.status===403)status('Tài khoản chưa có quyền sử dụng kho API.','denied','HTTP 403');else status('Chưa kết nối được kho API. Hãy kiểm tra lại.','error',(e.status?'HTTP '+e.status+' · ':'')+e.message)}
 finally{busy=false;render();notify()}
}
function slot(n){
 const provider=$(n+'-provider').value,model=$(n+'-model').value.trim(),api_key=$(n+'-api-key').value;
 if(!provider&&!model&&!api_key)return null;
 if(!providers.includes(provider)||!model)throw Error('Chọn provider và model hợp lệ.');
 if(!availableProviders.has(provider))throw Error('Nhà cung cấp chưa được bật trên máy chủ.');
 return {provider,model,api_key};
}
async function save(remove=false){
 if(!enabled||busy||(!remove&&!$('vault-confirm').checked))return;
 if(remove&&!confirm('Gỡ cả hai khóa API của '+people[selected][0]+' khỏi ứng dụng?'))return;
 const i=selected;
 try{
  const data={action:'ai_account_vault_save',role:role(i),expected_owner:owner,revision:cfg[i].revision,primary:remove?null:slot('primary'),fallback:remove?null:slot('fallback'),auto:!remove&&$('auto').checked,free_confirmed:true};
  if(!remove&&!data.primary)throw Error('Cần kết nối chính. Dùng nút gỡ khóa để xóa cấu hình.');
  if(!data.fallback)data.auto=false;
  busy=true;controls();list();notify();
  const promise=api(data);clearKeys();data.primary=null;data.fallback=null;
  const j=await promise;
  if(j.saved?.role!==role(i)||j.saved?.revision!==cfg[i].revision+1)throw Error('Chưa xác minh được kết quả lưu');
  cfg[i]=j.saved;status(remove?'Đã gỡ khóa của '+people[i][0]:'Đã lưu cấu hình và khóa mã hóa của '+people[i][0],'ready');
 }catch(e){if(e.status===401||e.status===403){enabled=false;owner=null;cfg=people.map(empty)}status('Chưa xác nhận được kết quả lưu. Kiểm tra lại trước khi tiếp tục.',e.status===401?'auth':e.status===403?'denied':'error',(e.status?'HTTP '+e.status+' · ':'')+e.message)}
 finally{clearKeys();busy=false;render();notify()}
}
form.addEventListener('input',e=>{
 if(e.target.id==='vault-confirm'){controls();return}
 form.dataset.vaultDirty='1';
 for(const n of names)if(e.target.id===n+'-provider'){providerHint(n);$(n+'-model').value='';$(n+'-api-key').value=''}
 $('vault-confirm').checked=false;
 for(const n of names)$(n+'-connection').value=$(n+'-provider').value?'vault-'+role(selected)+'-'+n:'';
 controls();
});
form.addEventListener('submit',e=>{e.preventDefault();save()});
$('vault-remove').onclick=()=>save(true);
$('vault-retry').onclick=()=>load();
$('search').addEventListener('input',list);
$('simulate').onclick=()=>{simulated=!simulated;simulation()};
$('export').onclick=()=>{
 if(!enabled||busy)return;
 const safe=cfg.map((c,i)=>({role:role(i),revision:c.revision,primary:c.primary?{provider:c.primary.provider,model:c.primary.model,connection:c.primary.connection,approved_until:c.primary.approved_until}:null,fallback:c.fallback?{provider:c.fallback.provider,model:c.fallback.model,connection:c.fallback.connection,approved_until:c.fallback.approved_until}:null,auto:c.auto}));
 const url=URL.createObjectURL(new Blob([JSON.stringify(safe,null,2)],{type:'application/json'})),a=document.createElement('a');a.href=url;a.download='ai-office-connections.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
};
window.addEventListener('pagehide',()=>{clearKeys();form.dataset.vaultDirty='1'});
window.addEventListener('pageshow',e=>{if(e.persisted)load()});
render();load();
