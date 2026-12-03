// Deliberately local, no network, no HTML interpretation.
const hex=/^[a-f0-9]{64}$/;
const str=(x,n)=>typeof x==='string'&&x.length<=n&&x.trim().length>0;
export function validatePack(p){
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
