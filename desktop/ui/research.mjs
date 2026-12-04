import {allowed,indexDoc,search,evidence,MAX_FILES,MAX_DOCS,MAX_TOTAL} from './research-core.mjs';
import {parseFile} from './research-parsers.mjs';
import {draft,buildEvidenceBundle} from './evidence-review-core.mjs';
const $=id=>document.getElementById(id);
let folders=[],docs=[],selected=new Map(),generation=0,busy=false,serial=0,skips=0,totalRead=0,packVersion=0,packText='';
function renderFolders(){
 const out=$('research-folders');out.replaceChildren();
 for(const f of folders){const row=document.createElement('div'),name=document.createElement('span'),btn=document.createElement('button');row.className='folder-row';name.textContent=f.name+' · '+f.count+' tệp có nội dung';btn.textContent='Thu hồi';btn.type='button';btn.disabled=busy;btn.onclick=()=>{folders=folders.filter(x=>x.id!==f.id);docs=docs.filter(x=>x.folder!==f.id);for(const [id,x] of selected)if(x.folder===f.id)selected.delete(id);totalRead=folders.reduce((n,x)=>n+x.read,0);skips=folders.reduce((n,x)=>n+x.skips,0);renderFolders();render();};row.append(name,btn);out.append(row)}
 $('research-summary').textContent=folders.length+' thư mục · '+docs.length+' tài liệu đọc được · '+skips+' tệp bỏ qua';
 $('research-folder').disabled=busy;$('research-clear').disabled=!folders.length&&!busy;
}
function reset(){generation++;folders=[];docs=[];selected.clear();skips=0;totalRead=0;busy=false;$('research-folder').value='';$('research-output').value='';$('research-status').textContent='Đã thu hồi toàn bộ thư mục trong phiên này.';renderFolders();render()}
$('research-clear').onclick=reset;
$('research-folder').onchange=async e=>{
 if(busy)return;const files=e.target.files,fileCount=files.length;const limit=Math.min(fileCount,MAX_FILES),chosen=Array.from({length:limit},(_,i)=>files[i]);e.target.value='';if(!chosen.length)return;
 const gen=++generation,id=++serial,root=chosen[0].webkitRelativePath?.split('/')[0]||'Thư mục được chọn';const folder={id,name:root,count:0,read:0,skips:fileCount-limit};folders.push(folder);skips+=folder.skips;busy=true;invalidatePack();renderFolders();
 try{for(let i=0;i<chosen.length;i++){
  if(gen!==generation)return;
  const file=chosen[i],path=file.webkitRelativePath||file.name;
  if(docs.length>=MAX_DOCS||!allowed(path,file.size)||totalRead+file.size>MAX_TOTAL){skips++;folder.skips++;continue}
  totalRead+=file.size;folder.read+=file.size;
  $('research-status').textContent='Đang lập chỉ mục '+(i+1)+'/'+chosen.length+' · '+path;
  try{const d=await parseFile(file,path);if(gen!==generation)return;if(!d.parts.length){skips++;folder.skips++;continue}docs.push(indexDoc({...d,folder:id,key:id+':'+i}));folder.count++}
  catch{if(gen!==generation)return;skips++;folder.skips++}
  if(i%8===0)await new Promise(resolve=>setTimeout(resolve,0));
 }}finally{if(gen===generation){busy=false;$('research-status').textContent='Đã lập chỉ mục cục bộ. Tệp vượt giới hạn, scan PDF, mã hóa hoặc không đọc được đã bỏ qua.';renderFolders();render()}}
};
function node(tag,text){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;return n}
function render(){
 const out=$('research-results');out.replaceChildren();const q=$('research-query').value.trim();const results=search(docs,q);
 for(const r of results){
  const card=node('article');card.className='research-hit';const top=node('div');top.className='hit-top';
  const title=node('strong',r.doc.path),match=node('small',r.matched+'/'+r.total+' từ khóa');top.append(title,match);card.append(top);
  if(r.part){card.append(node('small',r.part.location),node('p',r.part.text));const id=r.doc.key+':'+r.part.location,cb=node('input'),label=node('label');cb.type='checkbox';cb.checked=selected.has(id);cb.onchange=()=>{if(cb.checked&&selected.size>=30){cb.checked=false;$('research-status').textContent='Tối đa 30 đoạn bằng chứng.';return}if(cb.checked)selected.set(id,{...evidence(r),folder:r.doc.folder,id:'ev-local-'+r.doc.sha256+'-'+selected.size});else selected.delete(id);renderSelection()};label.append(cb,node('span','Chọn đoạn làm bằng chứng'));card.append(label)}
  else card.append(node('p','Khớp tên tệp; không tìm thấy đoạn nội dung khớp.'));
  out.append(card);
 }
 if(!results.length)out.append(node('p',q?'Không có kết quả phù hợp trong chỉ mục hiện tại.':'Nhập chủ đề hoặc từ khóa để tìm tài liệu.'));
 $('research-count').textContent=results.length+' kết quả (tối đa 50)';renderSelection();
}
function invalidatePack(){packVersion++;packText='';$('research-pack-json').value='';$('research-pack-json').hidden=true;$('research-pack-consent').checked=false;$('research-pack-consent').disabled=true;$('research-pack-export').disabled=true;$('research-pack-preview').disabled=busy||!selected.size;$('research-pack-status').textContent='Chưa chuẩn bị gói.'}
function renderSelection(){
 invalidatePack();
 const out=$('research-selected');out.replaceChildren();let i=0;
 for(const [key,v] of selected){const row=node('div');row.className='folder-row';const label=node('span',(++i)+'. '+v.source+' · '+v.location),btn=node('button','Bỏ');btn.type='button';btn.onclick=()=>{selected.delete(key);render()};row.append(label,btn);out.append(row)}
 $('research-selected-count').textContent=selected.size+' đoạn đã chọn';$('research-draft').disabled=!selected.size;$('research-output').value='';
}
$('research-search').onclick=render;$('research-query').oninput=render;
$('research-draft').onclick=()=>{
 try{const q=$('research-query').value.trim(),facts=[...selected.values()].map((f,i)=>({...f,id:'local-'+(i+1)}));$('research-output').value=draft(facts,$('research-kind').value,q,new Set(facts.map(f=>f.id)));}catch(e){$('research-status').textContent=e.message}
};
$('research-kind').onchange=()=>{$('research-output').value=''};
$('research-pack-preview').onclick=async()=>{
 if(busy||!selected.size)return;
 invalidatePack();const version=packVersion;$('research-pack-preview').disabled=true;
 try{
  const bundle=await buildEvidenceBundle([...selected.values()]);
  if(version!==packVersion||busy)return;
  packText=JSON.stringify(bundle,null,2);$('research-pack-json').value=packText;$('research-pack-json').hidden=false;$('research-pack-consent').disabled=false;
  $('research-pack-status').textContent='Kiểm tra toàn bộ gói trước khi đồng ý lưu. Không có dữ liệu gửi qua mạng.';
 }catch(e){if(version===packVersion)$('research-pack-status').textContent=e.message}
 finally{if(version===packVersion)$('research-pack-preview').disabled=busy||!selected.size}
};
$('research-pack-consent').onchange=()=>{$('research-pack-export').disabled=busy||!packText||!$('research-pack-consent').checked};
$('research-pack-export').onclick=()=>{
 if(busy||!packText||!$('research-pack-consent').checked)return;
 const a=document.createElement('a'),url=URL.createObjectURL(new Blob([packText],{type:'application/json;charset=utf-8'}));
 a.href=url;a.download='office-evidence-bundle.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
 $('research-pack-consent').checked=false;$('research-pack-export').disabled=true;$('research-pack-status').textContent='Đã yêu cầu lưu tệp; kiểm tra thư mục tải xuống. Không gửi Cloud.';
};
renderFolders();render();
