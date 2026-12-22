export function parseCSV(text,maxRows=20000){
 const rows=[];let row=[],field='',quoted=false,after=false;let truncated=false;
 function push(){row.push(field);field='';after=false}
 function finish(){push();if(row.some(v=>v!==''))rows.push(row);row=[]}
 for(let i=0;i<text.length;i++){let c=text[i];if(quoted){if(c==='"'){if(text[i+1]==='"'){field+='"';i++}else{quoted=false;after=true}}else field+=c;continue}
 if(c==='"'&&!field&&!after){quoted=true;continue}
 if(c===','){push();continue}
 if(c==='\r'||c==='\n'){if(c==='\r'&&text[i+1]==='\n')i++;finish();if(rows.length>=maxRows+1){truncated=i<text.length-1;break}continue}
 if(after&&c.trim())throw Error('CSV không hợp lệ sau dấu ngoặc kép');field+=c}
 if(quoted)throw Error('CSV có trường chưa đóng ngoặc kép');
 if(!truncated&&(row.length||field))finish();
 return {rows:rows.slice(0,maxRows+1),truncated:truncated||rows.length>maxRows+1}
}
export function summarizeCSV(text){
 const {rows,truncated}=parseCSV(text.replace(/^\uFEFF/,''));
 if(!rows.length)throw Error('CSV trống');
 const [header,...data]=rows;
 const stats=header.slice(0,60).map(()=>({n:0,sum:0,min:Infinity,max:-Infinity,last:null}));
 const numeric=/^[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?$/;
 let malformedRows=0;
 // Visit each row once; each column still accumulates in original row order.
 for(const row of data){
  if(row.length!==header.length){malformedRows++;continue}
  for(let i=0;i<stats.length;i++){
   const s=row[i]?.trim();
   if(!s||!numeric.test(s))continue;
   const v=Number(s);
   if(!Number.isFinite(v))continue;
   const state=stats[i];
   state.n++;state.sum+=v;state.min=Math.min(state.min,v);state.max=Math.max(state.max,v);state.last=v;
  }
 }
 const columns=stats.map(({n,sum,min,max,last},i)=>({name:header[i].trim()||'Cột '+(i+1),numericCount:n,min:n?min:null,max:n?max:null,mean:n&&Number.isFinite(sum)?sum/n:null,last}));
 return {kind:'csv',rows:data.length,columnsTotal:header.length,columns,malformedRows,truncated};
}
export function permitted(path){return !path.split(/[\\/]/).some(n=>n.startsWith('.')||/^(?:node_modules|venv|__pycache__|secrets?|credentials?|private|id_rsa|id_ed25519)$/i.test(n)||/(?:secret|credential|api[_-]?key|password|token)/i.test(n))&&!/\.(pem|key|pfx|p12|env|pt|pth|ckpt|onnx|exe|dll|bin|zip)$/i.test(path)}
export function classify(path){if(!permitted(path))return 'excluded';const ext=path.split('.').pop().toLowerCase();return ext==='csv'?'csv':ext==='json'?'json':['txt','md','log','py','yaml','yml','ipynb','js','ts','tex','html'].includes(ext)?'text':'metadata'}
export function summarizeJSON(text){const value=JSON.parse(text);return {kind:'json',shape:Array.isArray(value)?'array':value===null?'null':typeof value,entries:Array.isArray(value)?value.length:value&&typeof value==='object'?Object.keys(value).length:1,keys:value&&typeof value==='object'&&!Array.isArray(value)?Object.keys(value).slice(0,60):[]}}
