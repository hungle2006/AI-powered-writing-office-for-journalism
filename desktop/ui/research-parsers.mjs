import {chunks,textParts} from './research-core.mjs';
// OOXML ZIP central-directory metadata is validated before bounded streaming decompression.
// No archive entries are written to disk; no external relationships are followed.
const utf=new TextDecoder('utf-8',{fatal:true});
function zipEntries(bytes){
 const v=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength),u16=i=>v.getUint16(i,true),u32=i=>v.getUint32(i,true);
 let end=-1;for(let i=bytes.length-22;i>=Math.max(0,bytes.length-65557);i--)if(u32(i)===0x06054b50&&i+22+u16(i+20)===bytes.length){end=i;break}
 if(end<0||u16(end+4)||u16(end+6)||u16(end+8)!==u16(end+10))throw Error('ZIP nhiều phần hoặc không hợp lệ');
 const count=u16(end+10),start=u32(end+16),len=u32(end+12);if(count>256||start+len!==end)throw Error('ZIP vượt giới hạn hoặc ZIP64');
 const entries=new Map();let pos=start,total=0;
 for(let i=0;i<count;i++){
  if(pos+46>end||u32(pos)!==0x02014b50)throw Error('ZIP directory lỗi');
  const flags=u16(pos+8),method=u16(pos+10),comp=u32(pos+20),size=u32(pos+24),n=u16(pos+28),extra=u16(pos+30),comment=u16(pos+32),offset=u32(pos+42);
  if(pos+46+n+extra+comment>end||flags&1||![0,8].includes(method)||size>2000000||size>Math.max(1,comp)*200||(total+=size)>12000000)throw Error('ZIP vượt giới hạn hoặc mã hóa');
  const name=utf.decode(bytes.subarray(pos+46,pos+46+n));
  if(entries.has(name)||name.startsWith('/')||name.includes('\\')||name.split('/').includes('..')||/(\.bin|\.exe|\.dll)$/i.test(name)||/externallinks\//i.test(name))throw Error('ZIP chứa nội dung không cho phép');
  if(offset+30>start||u32(offset)!==0x04034b50||u16(offset+8)!==method||u16(offset+6)&1)throw Error('ZIP local header lỗi');
  const localNameLen=u16(offset+26),localExtra=u16(offset+28),data=offset+30+localNameLen+localExtra;
  if(data+comp>start||utf.decode(bytes.subarray(offset+30,offset+30+localNameLen))!==name)throw Error('ZIP phạm vi dữ liệu lỗi');
  entries.set(name,{data,comp,size,method});pos+=46+n+extra+comment;
 }
 if(pos!==end)throw Error('ZIP directory length mismatch');return entries;
}
async function xml(bytes,entries,name){
 const e=entries.get(name);if(!e)throw Error('Thiếu phần XML');
 let raw;
 if(e.method===0){if(e.comp!==e.size)throw Error('ZIP size mismatch');raw=bytes.subarray(e.data,e.data+e.comp)}
 else{
  const reader=new Blob([bytes.subarray(e.data,e.data+e.comp)]).stream().pipeThrough(new DecompressionStream('deflate-raw')).getReader();
  const output=new Uint8Array(e.size);let pos=0;
  try{while(true){const {value,done}=await reader.read();if(done)break;if(pos+value.length>e.size)throw Error('Giải nén vượt giới hạn');output.set(value,pos);pos+=value.length}if(pos!==e.size)throw Error('ZIP size mismatch');raw=output}finally{await reader.cancel().catch(()=>{})}
 }
 const s=utf.decode(raw);if(/<!\s*(DOCTYPE|ENTITY)/i.test(s)||s.includes('\0'))throw Error('XML chứa khai báo không cho phép');
 const d=new DOMParser().parseFromString(s,'application/xml');if(d.querySelector('parsererror'))throw Error('XML không hợp lệ');return d;
}
const W='http://schemas.openxmlformats.org/wordprocessingml/2006/main',S='http://schemas.openxmlformats.org/spreadsheetml/2006/main';
const nodes=(x,ns,tag)=>Array.from(x.getElementsByTagNameNS(ns,tag));
const joined=(x,ns,tag)=>nodes(x,ns,tag).map(n=>n.textContent).join('');
export async function officeParts(bytes,ext){
 const z=zipEntries(bytes),out=[];let chars=0;
 function add(text,loc){if(!text.trim())return;if(chars+text.length>180000||out.length>=150)return;chars+=text.length;out.push(...chunks(text,loc).slice(0,150-out.length))}
 if(ext==='docx'){const d=await xml(bytes,z,'word/document.xml');for(const [i,p] of nodes(d,W,'p').entries())add(joined(p,W,'t'),'Đoạn '+(i+1))}
 else{
  let strings=[];if(z.has('xl/sharedStrings.xml')){const d=await xml(bytes,z,'xl/sharedStrings.xml');strings=nodes(d,S,'si').map(x=>joined(x,S,'t'));if(strings.length>10000)throw Error('Quá nhiều shared strings')}
  const sheets=[...z.keys()].filter(x=>/^xl\/worksheets\/sheet\d+\.xml$/.test(x)).sort();if(!sheets.length||sheets.length>20)throw Error('Sheet ngoài giới hạn');
  for(const name of sheets){const d=await xml(bytes,z,name);let count=0;const seen=new Set();for(const c of nodes(d,S,'c')){
   if(++count>10000)throw Error('Quá nhiều ô');const ref=c.getAttribute('r');if(!ref||!/^[A-Z]{1,3}[1-9]\d{0,6}$/.test(ref)||seen.has(ref))throw Error('Ô không hợp lệ');seen.add(ref);
   if(nodes(c,S,'f').length)continue;const t=c.getAttribute('t');let value=nodes(c,S,'v')[0]?.textContent||'';
   if(t==='s'){if(!/^\d{1,6}$/.test(value)||Number(value)>=strings.length)throw Error('Shared string lỗi');value=strings[Number(value)]}
   else if(t==='inlineStr')value=joined(c,S,'t');else if(t==='e'||t==='b')continue;
   add(value,name.replace('xl/worksheets/','')+' · '+ref);
  }}
 }
 return out;
}
async function pdfParts(bytes){
 const pdfjs=await import('./vendor/pdf.mjs');
 pdfjs.GlobalWorkerOptions.workerSrc=new URL('./vendor/pdf.worker.mjs',import.meta.url).href;
 const loading=pdfjs.getDocument({data:bytes,isEvalSupported:false,useWasm:false,disableFontFace:true,useSystemFonts:false,disableAutoFetch:true,disableStream:true,useWorkerFetch:false,stopAtErrors:true});
 loading.onPassword=()=>{loading.destroy().catch(()=>{})};
 let timer;const timeout=new Promise((_,reject)=>{timer=setTimeout(()=>reject(Error('PDF vượt thời gian đọc')),12000)});
 const run=async()=>{const pdf=await loading.promise;if(pdf.numPages>100)throw Error('PDF quá 100 trang');const out=[];let chars=0;for(let i=1;i<=pdf.numPages;i++){
  const page=await pdf.getPage(i);const c=await page.getTextContent();const text=c.items.map(x=>typeof x.str==='string'?x.str+(x.hasEOL?'\n':' '):'').join('');page.cleanup();
  if((chars+=text.length)>180000)break;out.push(...chunks(text,'Trang '+i).slice(0,150-out.length));if(out.length>=150)break;
 }return out};
 try{return await Promise.race([run(),timeout])}finally{clearTimeout(timer);await loading.destroy().catch(()=>{})}
}
export async function parseFile(file,path){
 const bytes=new Uint8Array(await file.arrayBuffer()),digest=await crypto.subtle.digest('SHA-256',bytes),sha256=Array.from(new Uint8Array(digest)).map(x=>x.toString(16).padStart(2,'0')).join('');
 const ext=path.split('.').pop().toLowerCase();let parts;
 if(ext==='pdf')parts=await pdfParts(bytes);else if(ext==='docx'||ext==='xlsx')parts=await officeParts(bytes,ext);else parts=textParts(utf.decode(bytes));
 return {path,sha256,parts,bytes:file.size,ext};
}
