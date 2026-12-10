import test from 'node:test';
import assert from 'node:assert/strict';
import {importPdfPages,defaultPdfPages} from './public/scientific-page-import.mjs';
const result={source_sha256:'a'.repeat(64),extraction_method:'ocr',pages:[{page:1,text:'Dân số 101.112.656'},{page:2,text:'Đà Nẵng'},{page:3,text:'Bảng dữ liệu'},{page:4,text:'Kết luận'}]};
test('select multiple OCR pages, preserve original provenance and accents',()=>{
 const x=importPdfPages([],result,'2,4');
 assert.equal(x.added,2);assert.equal(x.rows[0].text,'Đà Nẵng');assert.match(x.rows[0].title,/OCR chưa đối chiếu.*trang 2$/);assert.equal(x.rows[1].text,'Kết luận');
 assert.equal(defaultPdfPages(result,10),'1,2');assert.equal(defaultPdfPages(result,12),'');
});
test('reject unavailable pages and over-capacity atomically',()=>{
 const rows=Array.from({length:11},(_,i)=>({title:String(i),text:'existing',url:''}));
 assert.throws(()=>importPdfPages(rows,result,'1,2'));assert.equal(rows.length,11);
 for(const value of ['5','0','1-4','1,,2',''])assert.throws(()=>importPdfPages([],result,value));
 assert.throws(()=>importPdfPages([], {...result,pages:[{page:1,text:'x'.repeat(10001)}]},'1'));
});
test('skip exact duplicate and preserve changed text as distinct',()=>{
 const rows=importPdfPages([],result,'1').rows;
 const x=importPdfPages(rows,result,'1,2,2');assert.equal(x.duplicates,1);assert.equal(x.added,1);
 assert.throws(()=>importPdfPages(rows,result,'1'));
 assert.equal(importPdfPages(rows,{...result,pages:[{page:1,text:'Bản OCR đã sửa'}]},'1').rows.length,2);
});
