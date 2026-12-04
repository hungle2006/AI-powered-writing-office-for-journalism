import {validatePack,draft} from './evidence-review-core.mjs?v=bundle-1';
const $=id=>document.getElementById(id);let facts=[],selected=new Set(),result='',generation=0;
function invalidate(){result='';$('ev-output').textContent='';$('ev-export').disabled=true}
function clear(){facts=[];selected.clear();invalidate();$('ev-list').replaceChildren();$('ev-status').textContent='Chưa chọn tệp.'}
$('ev-file').addEventListener('change',async e=>{
 const current=++generation;clear();const file=e.target.files[0];if(!file)return;
 try{if(file.size>500000)throw Error('Giới hạn 500 KB');const next=validatePack(JSON.parse(await file.text()));if(current!==generation)return;facts=next;
 for(const f of facts){const label=document.createElement('label'),cb=document.createElement('input'),text=document.createElement('span');cb.type='checkbox';cb.addEventListener('change',()=>{cb.checked?selected.add(f.id):selected.delete(f.id);invalidate()});text.textContent=f.value+' — '+f.source+' · '+f.location;label.append(cb,text);$('ev-list').append(label)}
 $('ev-status').textContent='Đã đọc '+facts.length+' bằng chứng. Chọn mục được phép sử dụng. SHA256 do tệp khai báo, chưa đối chiếu nguồn gốc.';
 }catch(err){if(current===generation)$('ev-status').textContent=err.message}
});
$('ev-build').addEventListener('click',()=>{invalidate();try{result=draft(facts,$('ev-kind').value,$('ev-topic').value.trim(),selected);$('ev-output').textContent=result;$('ev-export').disabled=false;$('ev-status').textContent='Bản nháp cục bộ, không gọi AI.'}catch(err){$('ev-status').textContent=err.message}});
for(const id of ['ev-topic','ev-kind'])$(id).addEventListener('input',invalidate);
$('ev-export').addEventListener('click',()=>{if(!result)return;const a=document.createElement('a'),url=URL.createObjectURL(new Blob([result],{type:'text/markdown;charset=utf-8'}));a.href=url;a.download='office-evidence-draft.md';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});
