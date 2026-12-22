// Deterministic, local lexical retrieval. Nothing in this module accesses network or disk paths.
export const MAX_FILES=2000,MAX_DOCS=150,MAX_TOTAL=40*1024*1024,MAX_TEXT=2*1024*1024;
const textExt=new Set(['txt','md','csv','json','log','py','js','ts','c','cpp','h','yaml','yml','tex','ipynb','xml']);
const docExt=new Set(['pdf','docx','xlsx']);
export const normalize=s=>s.normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().replace(/đ/g,'d');
export function allowed(path,size){
 if(typeof path!=='string'||!path||path.length>2048||/[\\:\x00-\x1f]/.test(path)||path.split('/').some(x=>!x||x==='..'||x.startsWith('.')||/^(node_modules|venv|__pycache__|private|secrets?|credentials?|id_rsa|id_ed25519)$/i.test(x)||/(secret|credential|api[_-]?key|password|token)/i.test(x)))return false;
 const ext=path.split('.').pop().toLowerCase();
 return Number.isSafeInteger(size)&&size>0&&(textExt.has(ext)?size<=MAX_TEXT:docExt.has(ext)&&size<=8*1024*1024);
}
export function chunks(text,location){
 if(typeof text!=='string')throw Error('Invalid text');
 const out=[];
 // Preserve actual line/page/cell references; split long passages without inventing text.
 for(let pos=0;pos<text.length&&out.length<150;pos+=1200){const value=text.slice(pos,pos+1200);if(value.trim())out.push({location:location+' · ký tự '+(pos+1)+'–'+(pos+value.length),text:value})}
 return out;
}
export function textParts(text){
 const out=[];const lines=text.split(/\r\n|\n|\r/);let start=0,buffer='';
 for(let i=0;i<lines.length&&out.length<150;i++){
  const line=lines[i];
  if(buffer.length+line.length+1>1200&&buffer){out.push(...chunks(buffer,'Dòng '+(start+1)+'–'+i));buffer='';start=i}
  if(line.length>1200){out.push(...chunks(line,'Dòng '+(i+1)));start=i+1;continue}
  buffer+=(buffer?'\n':'')+line;
 }
 if(buffer&&out.length<150)out.push(...chunks(buffer,'Dòng '+(start+1)+'–'+lines.length));
 return out.slice(0,150);
}
const stop=new Set(['va','cua','cac','cho','mot','nhung','ve','trong','voi','la','duoc','the','and','of','for','a','to','in','is']);
function words(s){return [...new Set((normalize(s).match(/[\p{L}\p{N}]+/gu)||[]).filter(x=>x.length>1&&!stop.has(x)))].slice(0,24)}
export function indexDoc(doc){
 return {...doc,nameNorm:normalize(doc.path),parts:doc.parts.map(p=>{const norm=normalize(p.text);return {...p,norm,terms:new Set(norm.match(/[\p{L}\p{N}]+/gu)||[])}})};
}
function wordsAll(s){return normalize(s).match(/[\p{L}\p{N}]+/gu)||[]}
export function search(docs,query,limit=50){
 if(typeof query!=='string'||query.length>300)return [];
 const tokens=words(query);if(!tokens.length)return [];
 const phrase=normalize(query.trim());
 const results=[];
 for(const d of docs){
  const nameTerms=new Set(wordsAll(d.nameNorm));let nameHits=tokens.filter(t=>nameTerms.has(t)).length;
  let best=null;const all=new Set(tokens.filter(t=>nameTerms.has(t)));
  for(const p of d.parts){
   const hits=tokens.filter(t=>p.terms.has(t));hits.forEach(x=>all.add(x));
   const exact=phrase.length>3&&p.norm.includes(phrase);
   const rank=hits.length*3+(exact?6:0);
   if(rank>0&&(!best||rank>best.rank))best={part:p,rank,hits:hits.length,exact};
  }
  if(!all.size)continue;
  const score=all.size/tokens.length*40+nameHits*5+(d.nameNorm.includes(phrase)?8:0)+(best?.rank||0);
  results.push({doc:d,part:best?.part||null,score,matched:all.size,total:tokens.length});
 }
 return results.sort((a,b)=>b.score-a.score||a.doc.path.localeCompare(b.doc.path)).slice(0,limit);
}
export function evidence(result){
 if(!result.part||!result.doc.sha256)throw Error('Không có nội dung để dùng làm bằng chứng');
 const p=result.part,d=result.doc;
 return {source:d.path,sha256:d.sha256,location:p.location,value:p.text,method:'Trích đoạn tài liệu cục bộ, chưa kiểm chứng độc lập'};
}
