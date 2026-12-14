import test from 'node:test';
import assert from 'node:assert/strict';
import {importOaBlocks} from './public/scientific-oa-import.mjs';
const digest='a'.repeat(64),text='Đà Nẵng 😀 teaching outcomes 12 percentage points.';
const result={document:{pmcid:'PMC9992853',title:'Computational education methods',authors:['Public Author'],document_sha256:digest,license_url:'https://creativecommons.org/licenses/by/4.0/',url:'https://europepmc.org/articles/PMC9992853',verification:'retrieved_not_fact_verified'},matches:[{source_id:'PMC9992853',source_sha256:digest,start:5,end:5+[...text].length,text}]};
test('OA import preserves complete selected Unicode excerpt, attribution and original offsets',()=>{
 const imported=importOaBlocks([],result);assert.equal(imported.added,1);
 assert.ok(imported.rows[0].text.endsWith(text));assert.match(imported.rows[0].text,/Public Author/);assert.match(imported.rows[0].text,/creativecommons.org\/licenses\/by\/4.0/);
 assert.ok(imported.rows[0].title.includes(digest));assert.match(imported.rows[0].title,/offsets 5–/);
 assert.equal(imported.rows[0].url,result.document.url);
 assert.throws(()=>importOaBlocks(imported.rows,result),/đã có/);
});
test('OA import rejects mismatched provenance, missing license and overflowing project atomically',()=>{
 for(const changed of [{...result,document:{...result.document,license_url:'https://example.org/'}},{...result,matches:[{...result.matches[0],end:6}]},{...result,matches:[{...result.matches[0],source_sha256:'b'.repeat(64)}]}])assert.throws(()=>importOaBlocks([],changed));
 const rows=Array.from({length:12},(_,i)=>({title:String(i),url:'',text:'existing'}));assert.throws(()=>importOaBlocks(rows,result),/12 nguồn/);assert.equal(rows.length,12);
 assert.throws(()=>importOaBlocks([],{...result,document:{...result.document,authors:['Long attribution '.repeat(1000)]}}),/10.000/);
});
test('NCBI imports keep the exact public article URL without accepting alternate hosts or IDs',()=>{
 const doc={...result.document,url:'https://pmc.ncbi.nlm.nih.gov/articles/PMC9992853/'};
 const rows=importOaBlocks([],{...result,document:doc}).rows;
 assert.equal(rows[0].url,doc.url);
 assert.ok(rows[0].text.includes(doc.url));
 for(const url of ['https://pmc.ncbi.nlm.nih.gov/articles/PMC1/','https://pmc.ncbi.nlm.nih.gov.invalid/articles/PMC9992853/']){
  assert.throws(()=>importOaBlocks([],{...result,document:{...doc,url}}),/không hợp lệ/);
 }
});
