import {QUESTIONS,PROTOCOL} from './decision-contract.mjs';
const prob=x=>typeof x==='number'&&Number.isFinite(x)&&x>=0&&x<=1;
export function validateAnalysis(raw){
 const a=raw?.answers;
 if(!a||typeof a!=='object'||Array.isArray(a)||Object.keys(a).sort().join()!==Object.keys(QUESTIONS).sort().join())throw Error('incomplete analysis');
 const answers={};
 for(const [name,q] of Object.entries(QUESTIONS)){
  const v=a[name];if(!v||v.type!==q.type)throw Error('invalid type');
  if(q.type==='noul'){if(!prob(v.noul))throw Error('invalid probability');answers[name]={type:'noul',noul:v.noul};continue}
  const keys=q.type==='choice'?Object.keys(q.criteria):q.criteria.map((_,i)=>String(i)),p=v.probabilities;
  if(!prob(v.confidence)||!p||Array.isArray(p)||typeof p!=='object'||Object.keys(p).sort().join()!==keys.slice().sort().join()||!keys.every(k=>prob(p[k]))||Math.abs(keys.reduce((s,k)=>s+p[k],0)-1)>.02)throw Error('invalid distribution');
  if(q.type==='choice'){
   if(!keys.includes(v.choice)||p[v.choice]+.00001<Math.max(...Object.values(p)))throw Error('invalid choice');
   answers[name]={type:'choice',choice:v.choice,confidence:v.confidence,probabilities:p};
  }else{
   const expected=keys.reduce((s,k)=>s+Number(k)*p[k],0);
   if(typeof v.score!=='number'||!Number.isFinite(v.score)||v.score<0||v.score>4||Math.abs(v.score-expected)>.06)throw Error('invalid score');
   answers[name]={type:'score',score:v.score,confidence:v.confidence,probabilities:p};
  }
 }
 const usage={};for(const k of ['input_tokens','output_tokens','reasoning_tokens'])if(Number.isSafeInteger(raw.usage?.[k])&&raw.usage[k]>=0&&raw.usage[k]<=10000000)usage[k]=raw.usage[k];
 return {protocol:PROTOCOL,answers,modelRevision:typeof raw.model==='string'&&raw.model.length>0&&raw.model.length<=160?raw.model:null,usage};
}
export {QUESTIONS,PROTOCOL};
