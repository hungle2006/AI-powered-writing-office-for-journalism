const people=[['Atlas','Giám đốc'],['Sofia','Nghiên cứu'],['Leo','Xử lý dữ liệu'],['Oliver','Trích dẫn'],['Mia','Viết nội dung'],['Noah','Phân tích'],['Eva','Kiểm chứng'],['Kai','Xác minh nguồn'],['Emma','Biên tập'],['Luna','Định dạng'],['Hugo','Kiểm định'],['Iris','Xuất bản']];
const providers=['Groq','Google Gemini','Cloudflare Workers AI','OpenRouter Free','API tương thích OpenAI','Code thuần'];
const key='awo-v29-preview-config';
const $=id=>document.getElementById(id);
const emptySlot=()=>({provider:'',model:'',connection:''});
const normalizeSlot=value=>Object.fromEntries(['provider','model','connection'].map(k=>[k,typeof value?.[k]==='string'?value[k]:'']));
let cfg=people.map(()=>({primary:emptySlot(),fallback:emptySlot(),auto:true,free:true}));
let selected=0, simulated=false;
try {
 const saved=JSON.parse(localStorage.getItem(key));
 if(Array.isArray(saved)&&saved.length===people.length)cfg=saved.map(c=>({primary:normalizeSlot(c?.primary),fallback:normalizeSlot(c?.fallback),auto:c?.auto!==false,free:c?.free!==false}));
}catch{/* A fresh profile starts with empty slots. */}
const valid=s=>s.provider==='Code thuần'||Boolean(s.provider&&s.model.trim()&&s.connection.trim());
function save(explicit=false){
 try{localStorage.setItem(key,JSON.stringify(cfg));$('save-status').textContent=explicit?'Đã lưu cấu hình':'Đã lưu trên thiết bị';$('save-status').dataset.state='saved';return true;}
 catch{$('save-status').textContent='Chưa lưu được. Hãy xuất JSON để giữ cấu hình.';$('save-status').dataset.state='error';return false;}
}
function counts(){
 const count=cfg.flatMap(c=>[c.primary,c.fallback]).filter(valid).length;
 $('count').replaceChildren(document.createTextNode(String(count)),Object.assign(document.createElement('span'),{textContent:'/24'}));
 for(const b of $('people').querySelectorAll('button')){const n=Number(b.dataset.index),ready=[cfg[n].primary,cfg[n].fallback].filter(valid).length;b.querySelector('.person-ready').textContent=ready?ready+'/2':'';}
}
function list(){
 const query=$('search').value.trim().toLocaleLowerCase('vi');
 const fragment=document.createDocumentFragment();
 people.forEach(([name,role],index)=>{
  if(!`${name} ${role}`.toLocaleLowerCase('vi').includes(query))return;
  const b=document.createElement('button');b.type='button';b.className='person-button';b.dataset.index=String(index);b.setAttribute('aria-pressed',String(index===selected));
  const initials=document.createElement('span');initials.className='person-initials';initials.textContent=name.slice(0,2).toUpperCase();initials.setAttribute('aria-hidden','true');
  const label=document.createElement('span');label.className='person-label';label.append(Object.assign(document.createElement('strong'),{textContent:name}),Object.assign(document.createElement('small'),{textContent:role}));
  const ready=document.createElement('span');ready.className='person-ready';ready.setAttribute('aria-label','Số kết nối đã thiết lập');
  b.append(initials,label,ready);b.addEventListener('click',()=>{selected=index;simulated=false;render();});fragment.append(b);
 });
 if(!fragment.childNodes.length){const p=document.createElement('p');p.className='no-people';p.textContent='Không tìm thấy nhân sự.';fragment.append(p);}
 $('people').replaceChildren(fragment);counts();
}
function simulation(){
 const c=cfg[selected];const s=simulated?(c.auto?c.fallback:null):c.primary;
 $('test-result').textContent=simulated?(s&&valid(s)?`Mô phỏng: dùng ${s.provider} dự phòng.`:c.auto?'Chưa thiết lập đủ nguồn dự phòng.':'Tự chuyển nguồn đang tắt.'):'Chỉ mô phỏng, không gọi API.';
 $('simulate').textContent=simulated?'Đặt lại mô phỏng':'Mô phỏng hết hạn mức';
}
function render(){
 const [name,role]=people[selected],c=cfg[selected];
 $('person-name').textContent=name;$('person-role').textContent=role;$('person-avatar').textContent=name.slice(0,2).toUpperCase();
 for(const slot of ['primary','fallback']){
  const select=$(slot+'-provider');select.replaceChildren(new Option('Chọn nhà cung cấp',''));
  const choices=[...providers];if(c[slot].provider&&!choices.includes(c[slot].provider))choices.push(c[slot].provider);
  for(const p of choices)select.add(new Option(p,p));
  for(const field of ['provider','model','connection'])$(slot+'-'+field).value=c[slot][field];
  const code=c[slot].provider==='Code thuần';$(slot+'-model').disabled=code;$(slot+'-connection').disabled=code;
 }
 $('auto').checked=c.auto;$('free').checked=c.free;
 $('save-status').textContent='Lưu trên thiết bị này';delete $('save-status').dataset.state;
 list();simulation();
}
$('settings-form').addEventListener('input',event=>{
 const el=event.target;if(!el.dataset.slot)return;
 const {slot,field}=el.dataset;cfg[selected][slot][field]=el.value;
 if(field==='provider'){const code=el.value==='Code thuần';$(slot+'-model').disabled=code;$(slot+'-connection').disabled=code;}
 save();counts();simulation();
});
for(const name of ['auto','free'])$(name).addEventListener('change',()=>{cfg[selected][name]=$(name).checked;save();simulation();});
$('settings-form').addEventListener('submit',event=>{event.preventDefault();save(true);counts();});
$('search').addEventListener('input',list);
$('simulate').addEventListener('click',()=>{simulated=!simulated;simulation();});
$('export').addEventListener('click',()=>{
 const blob=new Blob([JSON.stringify(people.map(([agent],i)=>({agent,...cfg[i]})),null,2)],{type:'application/json'});
 const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='ai-office-v29-config.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
});
render();
