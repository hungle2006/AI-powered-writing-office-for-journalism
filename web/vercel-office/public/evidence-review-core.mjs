// Deliberately local, no network, no HTML interpretation.
const hex=/^[a-f0-9]{64}$/;
const str=(x,n)=>typeof x==='string'&&x.length<=n&&x.trim().length>0;
function validateSingle(p){
 if(!p||p.schema!=='office.evidence.v1'||p.network_used!==false||p.status!=='waiting_approval'||!hex.test(p.source_sha256||'')||!Array.isArray(p.facts)||p.facts.length<1||p.facts.length>500)throw Error('Evidence Pack không hợp lệ hoặc chưa được hỗ trợ.');
 const ids=new Set();let chars=0;
 return p.facts.map(f=>{
  if(!f||typeof f.id!=='string'||!/^ev-[a-f0-9]{64}$/.test(f.id)||ids.has(f.id)||f.sha256!==p.source_sha256||!str(f.source,2048)||!str(f.method,500)||!f.location||typeof f.location!=='object')throw Error('Bằng chứng thiếu định danh hoặc nguồn.');
  ids.add(f.id);
  let value,location;
  if(str(f.text,4000)&&str(f.location.document,300)){value=f.text;location=f.location.document}
  else {
   if(!str(f.header,256)||!Number.isInteger(f.column)||f.column<1||!Number.isInteger(f.rows)||f.rows<0||f.rows>20000||!['training','validation','test','unspecified'].includes(f.split)||!Number.isInteger(f.numeric_count)||f.numeric_count<0||f.numeric_count>f.rows||f.location.csv_record_start!==2||f.location.csv_record_end!==f.rows+1)throw Error('Thống kê CSV không hợp lệ.');
   const valid=x=>x===null||(typeof x==='string'&&x.length<=150&&/^[+-]?\d+(?:\.\d+)?(?:[Ee][+-]?\d+)?$/.test(x));
   if(![f.min,f.max,f.mean].every(valid))throw Error('Giá trị thống kê không hợp lệ.');
   value=f.header+' | split='+f.split+' | n='+f.numeric_count+' | min='+(f.min??'—')+' | max='+(f.max??'—')+' | mean='+(f.mean??'—');
   location='CSV cột '+f.column+', bản ghi '+f.location.csv_record_start+'–'+f.location.csv_record_end;
  }
  chars+=value.length+f.source.length+f.method.length+location.length;
  if(chars>200000)throw Error('Vượt giới hạn nội dung.');
  return {id:f.id,source:f.source,sha256:f.sha256,location,value,method:f.method};
 });
}
const literal=s=>Array.from(s.replace(/[\r\n\t]+/g,' ').replace(/[<>]/g,c=>c==='<'?'‹':'›')).map(c=>c.charCodeAt(0)===96||'\\*_{}[]()!#|&'.includes(c)?'\\'+c:c).join('');
export function draft(facts,kind,topic,selected){
 if(!['journalism','academic'].includes(kind)||!str(topic,180)||!(selected instanceof Set))throw Error('Cần chủ đề và loại bài.');
 const chosen=facts.filter(f=>selected.has(f.id));if(!chosen.length)throw Error('Chọn ít nhất một bằng chứng.');
 const lines=['# '+literal(topic),'','BẢN NHÁP CHƯA DUYỆT — tổng hợp bằng code, chưa kiểm chứng độc lập.','',kind==='academic'?'## Phương pháp và kết quả có dữ liệu':'## Dữ kiện có nguồn'];
 for(const f of chosen)lines.push('- '+literal(f.value)+' ['+f.id+']');
 lines.push('','## Nguồn và vị trí');
 for(const f of chosen)lines.push('- '+f.id+' — '+literal(f.source)+' · '+literal(f.location)+' · SHA256 khai báo: '+f.sha256+' · '+literal(f.method));
 lines.push('','## Nội dung cần kiểm chứng','- Kiểm tra nguồn gốc, độ chính xác và quyền sử dụng tài liệu.','- Không suy ra quan hệ nhân quả hoặc bổ sung trích dẫn chưa xác minh.','- Cần biên tập và duyệt trước khi xuất bản.');
 return lines.join('\n');
}

/** Multi-source interchange; each source retains the original single-pack schema.
 * Imported hashes are declarations, not proof of authenticity. No network or file paths opened. */
export function validatePack(p){
 if(p?.schema!=='office.evidence-bundle.v1')return validateSingle(p);
 if(p.network_used!==false||p.status!=='waiting_approval'||!Array.isArray(p.packs)||p.packs.length<1||p.packs.length>30)throw Error('Gói nhiều nguồn không hợp lệ.');
 const all=[],ids=new Set(),sources=new Set();let chars=0;
 for(const pack of p.packs){
  if(!pack||pack.schema!=='office.evidence.v1'||sources.has(pack.source_sha256))throw Error('Nguồn trùng hoặc sai định dạng.');
  sources.add(pack.source_sha256);
  for(const f of validateSingle(pack)){
   if(ids.has(f.id)||all.length>=30)throw Error('Trùng mã bằng chứng hoặc quá 30 đoạn.');
   ids.add(f.id);chars+=f.source.length+f.location.length+f.value.length+f.method.length;
   if(chars>200000)throw Error('Vượt giới hạn nội dung.');all.push(f);
  }
 }
 return all;
}
const hashText=async s=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s))),v=>v.toString(16).padStart(2,'0')).join('');
export async function buildEvidenceBundle(selection){
 if(!Array.isArray(selection)||selection.length<1||selection.length>30)throw Error('Chọn từ 1 đến 30 đoạn.');
 const groups=new Map(),seen=new Set();
 for(const f of selection){
  if(!f||!hex.test(f.sha256||'')||!str(f.source,2048)||!str(f.location,300)||!str(f.value,4000)||!str(f.method,500))throw Error('Đoạn trích không hợp lệ.');
  // Copy only these fields, not folder handles, absolute paths, tokens or other metadata.
  const key=JSON.stringify([f.source,f.sha256,f.location,f.value]);
  const id='ev-'+await hashText(key);if(seen.has(id))continue;seen.add(id);
  if(!groups.has(f.sha256))groups.set(f.sha256,{schema:'office.evidence.v1',status:'waiting_approval',network_used:false,source_sha256:f.sha256,facts:[]});
  groups.get(f.sha256).facts.push({id,source:f.source,sha256:f.sha256,location:{document:f.location},text:f.value,method:f.method});
 }
 const bundle={schema:'office.evidence-bundle.v1',status:'waiting_approval',network_used:false,packs:[...groups.values()]};
 validatePack(bundle);
 if(new TextEncoder().encode(JSON.stringify(bundle,null,2)).length>500000)throw Error('Gói vượt 500 KB.');
 return bundle;
}

/** Match only quoted Evidence Pack IDs; this is not semantic verification. */
export function auditCitations(facts,text,selected){
 if(!Array.isArray(facts)||!(selected instanceof Set)||!str(text,12000))throw Error('Dán bản nháp từ 1 đến 12.000 ký tự.');
 const index=new Map(facts.map(f=>[f.id,f]));
 if(!index.size||!selected.size)throw Error('Nhập gói và chọn bằng chứng được phép dùng trước.');
 const hits=[],issues=[];
 const all=new Set(),visible=new Set();
 let matched=0,issueCount=0;
 for(const [lineNo,line] of text.split(/\r?\n/).entries()){
  for(const match of line.matchAll(/(?<!\\)\[(ev-[^\]\s]{1,100}|S[0-9]{1,8})\]/gi)){
   matched++;
   const id=match[1],fact=index.get(id);
   if(!fact||!selected.has(id)){
    issueCount++;
    if(issues.length<30)issues.push({id,line:lineNo+1,reason:fact?'not_selected':/^s\d/i.test(id)?'unmapped_label':'unknown'});
   }else{
    all.add(id);
    if(hits.length<60&&!visible.has(id)){hits.push({id,line:lineNo+1,source:fact.source,location:fact.location});visible.add(id);}
   }
  }
 }
 return {matched,linked:all.size,hits,issues,unused:[...selected].filter(id=>index.has(id)&&!all.has(id)).length,
  omittedIssues:issueCount-issues.length};
}
