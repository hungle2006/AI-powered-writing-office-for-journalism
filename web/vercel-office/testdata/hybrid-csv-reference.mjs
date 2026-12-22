// Frozen column-major summary oracle from 89e8de5; keep independent of optimization.
import {parseCSV} from '../public/hybrid-core.mjs';
export function referenceCSV(text){
 const {rows,truncated}=parseCSV(text.replace(/^\uFEFF/,''));
 if(!rows.length)throw Error('CSV trống');
 const [header,...data]=rows;
 const columns=header.slice(0,60).map((name,i)=>{
  let n=0,sum=0,min=Infinity,max=-Infinity,last=null;
  for(const row of data){
   if(row.length!==header.length)continue;
   const s=row[i]?.trim();
   if(!s||!/^[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?$/.test(s))continue;
   const v=Number(s);
   if(!Number.isFinite(v))continue;
   n++;sum+=v;min=Math.min(min,v);max=Math.max(max,v);last=v;
  }
  return {name:name.trim()||'Cột '+(i+1),numericCount:n,min:n?min:null,max:n?max:null,mean:n&&Number.isFinite(sum)?sum/n:null,last};
 });
 return {kind:'csv',rows:data.length,columnsTotal:header.length,columns,malformedRows:data.filter(r=>r.length!==header.length).length,truncated};
}
