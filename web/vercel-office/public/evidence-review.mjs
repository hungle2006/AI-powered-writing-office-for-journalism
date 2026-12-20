import {validatePack,draft,auditCitations} from './evidence-review-core.mjs?v=citations-2';
const $=id=>document.getElementById(id);let facts=[],selected=new Set(),result='',generation=0;
function clearAudit(){$('ev-audit-report').hidden=true;$('ev-audit-report').textContent=''}
function invalidate(announce=false){
 const hadResult=Boolean(result);clearAudit();result='';$('ev-output').textContent='';$('ev-export').disabled=true;
 if(announce&&hadResult)$('ev-status').textContent='Dữ liệu đã thay đổi. Tạo lại bản nháp để xuất Markdown.';
}
function clear(){facts=[];selected.clear();invalidate();$('ev-list').replaceChildren();$('ev-status').textContent='Chưa chọn tệp.'}
$('ev-file').addEventListener('change',async e=>{
 const current=++generation;clear();const file=e.target.files[0];if(!file)return;
 try{if(file.size>500000)throw Error('Giới hạn 500 KB');const next=validatePack(JSON.parse(await file.text()));if(current!==generation)return;facts=next;
 for(const f of facts){const label=document.createElement('label'),cb=document.createElement('input'),text=document.createElement('span'),value=document.createElement('span'),meta=document.createElement('small');cb.type='checkbox';cb.addEventListener('change',()=>{cb.checked?selected.add(f.id):selected.delete(f.id);invalidate(true)});text.className='ev-fact';value.textContent=f.value;meta.textContent=f.source+' · '+f.location;text.append(value,meta);label.append(cb,text);$('ev-list').append(label)}
 $('ev-status').textContent='Đã đọc '+facts.length+' bằng chứng. Chọn mục được phép sử dụng. SHA256 do tệp khai báo, chưa đối chiếu nguồn gốc.';
 }catch(err){if(current===generation)$('ev-status').textContent=err.message}
});
$('ev-build').addEventListener('click',()=>{invalidate();try{result=draft(facts,$('ev-kind').value,$('ev-topic').value.trim(),selected);$('ev-output').textContent=result;$('ev-export').disabled=false;$('ev-status').textContent='Bản nháp cục bộ, không gọi AI.'}catch(err){$('ev-status').textContent=err.message}});
for(const id of ['ev-topic','ev-kind'])$(id).addEventListener('input',()=>invalidate(true));
$('ev-export').addEventListener('click',()=>{if(!result)return;const a=document.createElement('a'),url=URL.createObjectURL(new Blob([result],{type:'text/markdown;charset=utf-8'}));a.href=url;a.download='office-evidence-draft.md';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)});

$('ev-audit-text').addEventListener('input',clearAudit);
$('ev-audit').addEventListener('click',()=>{
 const target=$('ev-audit-report');target.hidden=false;
 try{
  const a=auditCitations(facts,$('ev-audit-text').value.trim()||result,selected);
  // Same text as before, one line per entry; issues and the method limit carry their own tone.
  const lines=[[a.matched?a.linked+' mã trỏ tới bằng chứng đã chọn.':'Không thấy mã [ev-…] hoặc [S1] để đối chiếu.',a.matched?'':'ev-issue']];
  const reasons={not_selected:'Nguồn có trong gói nhưng chưa được chọn',unmapped_label:'Nhãn chưa gắn với một bằng chứng cụ thể',unknown:'Không tìm thấy mã này trong gói'};
  for(const issue of a.issues)lines.push(['Dòng '+issue.line+' · '+issue.id+': '+reasons[issue.reason]+'.','ev-issue']);
  if(a.omittedIssues)lines.push(['Còn '+a.omittedIssues+' tham chiếu cần xem.','ev-issue']);
  for(const h of a.hits)lines.push(['Dòng '+h.line+' · '+h.id+' → '+h.source+' · '+h.location,'']);
  if(a.unused)lines.push([a.unused+' bằng chứng đã chọn chưa được dẫn.','ev-issue']);
  lines.push(['Chỉ đối chiếu mã: cần người biên tập đọc và đối chiếu nội dung với nguồn.','ev-limit']);
  target.replaceChildren(...lines.flatMap(([text,tone],i)=>{const line=document.createElement('span');line.textContent=text;if(tone)line.className=tone;return i?['\n',line]:[line]}));
 }catch(err){target.textContent=err.message}
});

// Keep the current field visible if the usable viewport shrinks, without
// changing normal scrolling, focus, or the browser's pinch-zoom position.
const viewport=window.visualViewport;
let height=viewport?.height??innerHeight,scale=viewport?.scale??1,reveal=0;
(viewport??window).addEventListener('resize',()=>{
 const nextHeight=viewport?.height??innerHeight,nextScale=viewport?.scale??1;
 const shrank=nextHeight<height&&nextScale===1&&scale===1;
 height=nextHeight;scale=nextScale;
 if(!shrank)return;
 const field=document.activeElement;
 if(!field?.matches('#ev-topic,#ev-kind,#ev-audit-text'))return;
 cancelAnimationFrame(reveal);
 reveal=requestAnimationFrame(()=>{
  if(document.activeElement!==field||(viewport?.scale??1)!==1)return;
  const bounds=field.getBoundingClientRect(),offset=viewport?.offsetTop??0;
  const bottom=offset+(viewport?.height??innerHeight);
  const header=document.querySelector('.office-global-header')?.getBoundingClientRect();
  const top=Math.max(offset,header?.bottom??offset);
  if(top<bottom&&(bounds.bottom>bottom||bounds.top<top)){
   const position=top+Math.max(0,(bottom-top-bounds.height)/2);
   window.scrollBy({top:bounds.top-position,behavior:'instant'});
  }
 });
},{passive:true});
