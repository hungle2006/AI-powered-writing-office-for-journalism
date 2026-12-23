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

test('Cloud controller resets selection on saved result changes and never autosaves',async t=>{
 const nodes=new Map();
 const make=()=>({
  value:'',textContent:'',checked:false,hidden:false,files:[],dataset:{},children:[],
  replaceChildren(...items){this.children=items}, append(...items){this.children.push(...items)},
  add(...items){this.children.push(...items)},querySelectorAll(){return []},setAttribute(){},removeAttribute(){},focus(){},addEventListener(){},
 });
 const el=id=>nodes.get(id)||nodes.set(id,make()).get(id);
 const calls=[];
 const second={...result,pages:[{page:7,text:'Trang 7'},{page:8,text:'Trang 8'}]};
 const project={id:'fixture',revision:3,topic:'Fixture',kind:'news',status:'draft',sources:[],
   scientific_records:[
    {record_id:'first',operation:'evidence',project_revision:2,created_at:'2026-12-11',result},
    {record_id:'second',operation:'evidence',project_revision:3,created_at:'2026-12-11',result:second},
    {record_id:'stats',operation:'statistics',project_revision:3,created_at:'2026-12-11',result:{count:2}},
    {record_id:'citation',operation:'citation',project_revision:3,created_at:'2026-12-11',result:{
     operation:'citation',registry:'crossref',records:[{title:'Synthetic citation'}],
     editorial_updates:{limited:true,notices:[
      {direction:'updated_by',type:'retraction',doi:'10.1234/notice',source:'retraction-watch'},
      {direction:'update_to',type:'correction',doi:'10.1234/another',source:'publisher'},
     ]}
    }},
    {record_id:'citation-none',operation:'citation',project_revision:3,created_at:'2026-12-11',result:{
     operation:'citation',registry:'crossref',records:[{title:'Synthetic citation with no notices'}],
     editorial_updates:{limited:false,notices:[]}
    }},
   ]};
 const scoped={...project,id:'scoped',revision:8,sources:[{title:'Nguồn một',text:'Đà Nẵng'},{title:'Nguồn hai',text:'Đà Nẵng 12 kg'}]};
 const scopeRequests=[];
 const versions=new Map([
  ['document',{getElementById:el,querySelector:()=>make(),querySelectorAll:()=>[],createElement:make}],
  ['window',{addEventListener(){}}],['location',{hash:''}],
  ['sessionStorage',{getItem:()=>null,removeItem(){}}],['Option',class {constructor(text,value){Object.assign(this,{text,value})}}],
  ['fetch',async(_url,request)=>{
   const body=JSON.parse(request.body);calls.push(body.action);
   const data={status:{user:{id:'owner'}},list:{projects:[project,scoped]},get:{project:body.id===scoped.id?scoped:project},history:{revisions:[]},scientific_run:body.operation==='evidence'?{...result,schema:'office.scientific.v1',operation:'evidence',project_revision:3,pages:[],first_page:1,last_page:4,total_pages:5,next_page:5,ai_tokens:0}:{schema:'office.scientific.v1',operation:'knowledge',project_revision:8,ai_tokens:0,...(body.parameters?.source_ids?{source_scope:body.parameters.source_ids}:{})}}[body.action];
   assert.ok(data,'Unexpected request '+body.action);
   if(body.action==='scientific_run')scopeRequests.push(body);
   return {ok:true,json:async()=>data};
  }],
 ]);
 for(const [key,value] of versions){const old=Object.getOwnPropertyDescriptor(globalThis,key);
  Object.defineProperty(globalThis,key,{value,configurable:true,writable:true});
  t.after(()=>old?Object.defineProperty(globalThis,key,old):delete globalThis[key]);
 }
 await import('./public/cloud-google.mjs?ocr-ui-test');
 await new Promise(resolve=>setImmediate(resolve));
 assert.equal(el('cloud-workflow-return').hidden,true);
 await el('cloud-projects').children[1].onclick();
 assert.equal(el('scientific-knowledge-source-label').hidden,true);
 el('scientific-operation').value='knowledge';el('scientific-operation').oninput();
 assert.equal(el('scientific-knowledge-source-label').hidden,false);
 const scope=el('scientific-knowledge-source');
 assert.deepEqual(scope.children.map(x=>x.value),['','S1','S2']);
 el('scientific-query').value='Đà Nẵng';
 await el('scientific-run').onclick();
 assert.deepEqual(scopeRequests[0].parameters,{query:'Đà Nẵng'});
 scope.value='S2';scope.oninput();
 await el('scientific-run').onclick();
 assert.deepEqual(scopeRequests[1].parameters,{query:'Đà Nẵng',source_ids:['S2']});
 assert.equal(scopeRequests[1].revision,8);
 assert.equal(scopeRequests[1].retain,false);
 await el('cloud-projects').children[0].onclick();
 assert.equal(scope.value,'');
 assert.equal(scope.disabled,true);
 assert.deepEqual(scope.children.map(x=>x.value),['']);
 el('scientific-operation').value='evidence';el('scientific-operation').oninput();
 assert.equal(el('scientific-knowledge-source-label').hidden,true);
 const showRecord=id=>{el('scientific-record-list').value=id;el('scientific-record-open').onclick()};
 const rendered=node=>[node.textContent,...node.children.flatMap(rendered)].join(' ');
 showRecord('citation');
 assert.equal(el('scientific-summary').hidden,false);
 assert.match(rendered(el('scientific-summary')),/Ghi nhận trên tài liệu này: Thu hồi.*Retraction Watch/);
 assert.match(rendered(el('scientific-summary')),/Thông báo về tài liệu khác: Đính chính/);
 assert.match(rendered(el('scientific-summary')),/không xác nhận tình trạng hiện tại/i);
 showRecord('citation-none');
 assert.match(rendered(el('scientific-summary')),/Không thấy thông báo biên tập trong phản hồi này/);
 assert.doesNotMatch(rendered(el('scientific-summary')),/Thu hồi/);
 showRecord('first');
 assert.match(el('scientific-page-options').textContent,/1, 2, 3, 4/);
 el('scientific-pages').value='2,4';
 showRecord('second');
 assert.equal(el('scientific-pages').value,'7,8');
 showRecord('stats');
 assert.equal(el('scientific-page-label').hidden,true);
 assert.equal(el('scientific-pages').value,'');
 el('scientific-pdf').files=[new Blob(['%PDF-fixture'])];
 el('scientific-ocr').checked=true;
 el('scientific-ocr-start').valueAsNumber=1;
 await el('scientific-run').onclick();
 assert.match(el('scientific-status').textContent,/lượt sau bắt đầu từ trang 5.*không nhận dạng được văn bản/);
 assert.equal(el('scientific-pages').value,'');
 assert.equal(el('scientific-add-page').disabled,true);
 assert.equal(scopeRequests.length,3);
 assert.deepEqual(scopeRequests[2].parameters,{pdf_ocr:true,ocr_page_start:1,pdf_base64:btoa('%PDF-fixture')});
 assert.equal(scopeRequests[2].retain,false);
 el('scientific-pdf').files=[];
 el('scientific-ocr').checked=false;
 showRecord('first');
 el('scientific-pages').value='2,4';el('scientific-pages').oninput();
 el('scientific-add-page').onclick();
 const rows=JSON.parse(el('sources').value);
 assert.deepEqual(rows.map(r=>r.text),['Đà Nẵng','Kết luận']);
 assert.ok(rows.every(r=>r.title.includes(result.source_sha256)));
 assert.match(el('scientific-status').textContent,/Đã thêm 2 trang/);
 assert.equal(el('scientific-add-page').disabled,true);
 assert.equal(el('approve').disabled,true);
 assert.deepEqual(calls,['status','list','get','history','scientific_run','scientific_run','get','history','scientific_run']);
});
