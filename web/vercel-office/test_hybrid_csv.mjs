import test from 'node:test';
import assert from 'node:assert/strict';
import {summarizeCSV,summarizeJSON} from './public/hybrid-core.mjs';
import {referenceCSV} from './testdata/hybrid-csv-reference.mjs';

const compare=text=>assert.deepStrictEqual(summarizeCSV(text),referenceCSV(text));
test('numeric grammar, malformed rows, signed zero, overflow and summation order',()=>{
 const text='a,b,c,d\n1e16,-0,1e308,garbage\n1,-0,1e308,0x10\n-1e16,0,5,-.5e+2\nwrong\n1,2,3,4,5\n+3.,.25,1e999,Infinity\n  ,NaN, ,1e-2';
 compare(text);
 const result=summarizeCSV(text);
 assert.equal(result.malformedRows,2);
 assert.equal(result.columns[0].mean,.75);
 assert.ok(Object.is(result.columns[1].min,-0));
 assert.equal(result.columns[2].mean,null);
 assert.equal(result.columns[3].numericCount,2);
});
test('BOM, Unicode, quoted fields, embedded commas/newlines, blank header and CRLF',()=>{
 for(const text of ['\uFEFF" tên ",,"한글"\r\n"1","-2","3"\r\n"a,b",2,3\r\n"a\nb",1,9\r\n"escaped "" quote",3,4','x\r1\r2','x\n\n\n1','a,b\n"1" ,2','"" ,b\n1,2','a,b'])compare(text);
});
test('invalid CSV preserves exact errors',()=>{
 for(const text of ['', '\uFEFF','a,b\n"1,2','a,b\n"1"x,2']){
  let expected;
  try{referenceCSV(text)}catch(error){expected=error.message}
  assert.ok(expected);
  assert.throws(()=>summarizeCSV(text),error=>error.message===expected);
 }
});
test('row and column caps including discarded columns and malformed rows',()=>{
 const header=Array.from({length:64},(_,i)=>'h'+i).join(',');
 const row=Array.from({length:64},(_,i)=>String(i)).join(',');
 compare([header,row,row+',extra','1,2'].join('\n'));
 assert.equal(summarizeCSV(header+'\n'+row).columns.length,60);
 for(const n of [19999,20000,20001]){
  const text='a,b\n'+'1,2\n'.repeat(n);
  compare(text);
  assert.equal(summarizeCSV(text).rows,Math.min(n,20000));
  assert.equal(summarizeCSV(text).truncated,n>20000);
 }
});
test('deterministic mixed synthetic tables preserve full result',()=>{
 let seed=123456;
 const next=n=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed%n};
 const values=['0','-0','1e16','-1e16','1','+1.','-.5','1e-310','2e+13','"4"','"1,2"','"a\nb"','NaN','',' 5 ','1e309','無','-2'];
 for(let trial=0;trial<50;trial++){
  const width=1+next(70),rows=['h,'.repeat(width-1)+'z'];
  for(let i=0;i<100;i++){
   const count=i%11===0?1+next(width+3):width;
   rows.push(Array.from({length:count},()=>values[next(values.length)]).join(','));
  }
  compare(rows.join('\n'));
 }
});

test('JSON summary preserves shape, key order, numeric keys and prototype-like fields',()=>{
 for(const text of ['null','true','42','"text"','[1,null,3]','{"__proto__":1,"z":2,"10":0,"2":3}','{}']){
  const value=JSON.parse(text);
  const expected={kind:'json',shape:Array.isArray(value)?'array':value===null?'null':typeof value,entries:Array.isArray(value)?value.length:value&&typeof value==='object'?Object.keys(value).length:1,keys:value&&typeof value==='object'&&!Array.isArray(value)?Object.keys(value).slice(0,60):[]};
  assert.deepEqual(summarizeJSON(text),expected);
 }
 const big=JSON.stringify(Object.fromEntries(Array.from({length:1000},(_,i)=>['k'+i,i])));
 assert.equal(summarizeJSON(big).entries,1000);assert.equal(summarizeJSON(big).keys.length,60);
 assert.throws(()=>summarizeJSON('{'));
});
