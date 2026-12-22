// Run from the repo: node scripts/benchmarks/benchmark_hybrid_csv.mjs
import assert from 'node:assert/strict';
import {performance} from 'node:perf_hooks';
import {summarizeCSV} from '../../web/vercel-office/public/hybrid-core.mjs';
import {referenceCSV} from '../../web/vercel-office/testdata/hybrid-csv-reference.mjs';

const width=20, count=15000;
const rows=Array.from({length:count},(_,r)=>Array.from({length:width},(_,c)=>((r*37+c*17)%1000-500).toFixed(1)).join(','));
const csv=Array.from({length:width},(_,c)=>'column'+c).join(',')+'\n'+rows.join('\n');
assert.deepStrictEqual(summarizeCSV(csv),referenceCSV(csv));
const samples={columnMajor:[],rowMajor:[]},fns={columnMajor:referenceCSV,rowMajor:summarizeCSV};
for(let i=-3;i<12;i++){
 const order=i%2===0?['columnMajor','rowMajor']:['rowMajor','columnMajor'];
 for(const key of order){
  const t=performance.now();fns[key](csv);
  if(i>=0)samples[key].push(performance.now()-t);
 }
}
const median=values=>{const list=values.slice().sort((a,b)=>a-b);return (list[5]+list[6])/2};
const baseline=median(samples.columnMajor),optimized=median(samples.rowMajor);
console.log(JSON.stringify({bytes:Buffer.byteLength(csv),rows:count,columns:width,iterations:12,baselineMedianMs:baseline,optimizedMedianMs:optimized,reductionPercent:100*(1-optimized/baseline),parity:true},null,2));
