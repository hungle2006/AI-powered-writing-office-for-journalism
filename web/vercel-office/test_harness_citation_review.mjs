import test from 'node:test';
import assert from 'node:assert/strict';
import {checkDraftCitations,renderDraftCitations,renderCheckpointReview,renderSavedExcerpts,repairTriage,repairEvidenceRequest} from './public/harness-citation-review.mjs';

const id='web-'+'a'.repeat(24)+'-0', other='web-'+'b'.repeat(24)+'-1';
const row={evidence_id:id,excerpt:'literal excerpt',verification:'retrieved_not_fact_verified',body_sha256:'c'.repeat(64),url:'https://example.org/',title:'Example'};
const step=(task_id,source,state='completed')=>({task_id,state,tool:'native_search',result:{native_search:{schema:'office.harness-native.v1',packet:{schema:'office.web-evidence.v1',sources:[source]}}}});
const wf={project_id:'project',project_revision:4,nodes:[step('native',row),step('unrelated',{...row,evidence_id:other})]};
const project={id:'project',revision:4,sources:[{}]}, model={input:{deps:['native']}};

test('deduplicates syntax and matches only exact direct Native dependencies and project revision',()=>{
 const rows=checkDraftCitations(`[${id}] [S1] [S00] [S2] [${other}] [${id}] [web-invalid]`,model,wf,project);
 assert.deepEqual(rows.map(({id,kind})=>[id,kind]),[[id,'native'],['S1','project'],['S00','unresolved'],['S2','unresolved'],[other,'unresolved'],['web-invalid','unresolved']]);
 assert.equal(rows[0].source.excerpt,'literal excerpt');
 assert.deepEqual(checkDraftCitations('[S1]',model,wf,{...project,revision:5}),[{id:'S1',kind:'unresolved'}]);
 assert.deepEqual(checkDraftCitations('no references',model,wf,project),[]);
});
test('incomplete and conflicting checkpoints cannot make an ID matched',()=>{
 assert.equal(checkDraftCitations(`[${id}]`,model,{...wf,nodes:[step('native',row,'failed')]},project)[0].kind,'unresolved');
 const model2={input:{deps:['native','native2']}};
 const conflict=step('native2',{...row,excerpt:'different literal excerpt'});
 assert.equal(checkDraftCitations(`[${id}]`,model2,{...wf,nodes:[wf.nodes[0],conflict]},project)[0].kind,'unresolved');
});
test('render treats excerpts as text, suppresses unsafe links and never labels claims approved',()=>{
 const doc={createElement:tag=>({ownerDocument:doc,tag,children:[],append(x){this.children.push(x)},replaceChildren(){this.children=[]},setAttribute(k,v){this[k]=v},addEventListener(k,v){this[k]=v},focus(){this.focused=true}})};
 const root=doc.createElement('div');
 renderDraftCitations(root,[{id,kind:'native',source:{...row,excerpt:'<img src=x>',url:'javascript:alert(1)'}},{id:other,kind:'native',source:row}]);
 assert.match(root.children[0].textContent,/không phê duyệt xuất bản/);
 const [unsafe,safe]=root.children[1].children;
 assert.equal(unsafe.children.find(c=>c.tag==='blockquote').textContent,'<img src=x>');
 assert.equal(unsafe.children.some(c=>c.tag==='a'),false);
 assert.equal(safe.children.find(c=>c.tag==='a').href,'https://example.org/');
 renderDraftCitations(root,[]);
 assert.match(root.children[1].textContent,/Chưa thấy mã nguồn/);
});

test('a full snapshot ID suggests only an unambiguous excerpt and remains unapproved',()=>{
 const full='a'.repeat(64), exact={...row,id:full};
 const view={...wf,nodes:[step('native',exact)]};
 const refs=checkDraftCitations(`[${full}] [web-${full}]`,model,view,project);
 assert.deepEqual(refs.map(x=>x.kind),['source-only','source-only']);
 assert.equal(refs[0].source.evidence_id,id);
 view.nodes[0].result.native_search.packet.sources.push({...exact,evidence_id:'web-'+'a'.repeat(24)+'-20'});
 assert.deepEqual(checkDraftCitations(`[${full}]`,model,view,project),[{id:full,kind:'unresolved'}]);
});

test('title disagreements cannot silently select one saved excerpt',()=>{
 const input={input:{deps:['native','native2']}};
 assert.equal(checkDraftCitations(`[${id}]`,input,{...wf,nodes:[wf.nodes[0],step('native2',{...row,title:'different title'})]},project)[0].kind,'unresolved');
});
test('Eva checkpoint shows warnings first, exact excerpts as text, and no approval',()=>{
 const doc={createElement:tag=>({ownerDocument:doc,tag,children:[],append(x){this.children.push(x)},replaceChildren(){this.children=[]},setAttribute(k,v){this[k]=v},addEventListener(k,v){this[k]=v},focus(){this.focused=true}})};
 const root=doc.createElement('div');
 const report={
  citation_audit:{warning_lines:1,warnings:[{line:3,reasons:['numeric_clause_without_source_id','conflicting_source_identity']}]},
  numeric_trace:{truncated:true,items:[
   {line:2,value:'25',status:'literal_match',matches:[]},
   {line:4,value:'25',status:'numeric_context_requires_review',context_warnings:['different_explicit_unit','missing_explicit_percent_unit','different_explicit_as_of_date','different_explicit_population','different_explicit_sample_size','different_explicit_denominator'],
    matches:[{source_id:'S1',text:'<em>25 years</em>'}]},
   {line:5,value:'999',status:'not_found_in_cited_excerpts',matches:[]},
  ]},
 };
 assert.equal(renderCheckpointReview(root,report),true);
 const content=el=>[el.textContent,...el.children.flatMap(content)];
 const text=content(root).join('|');
 assert.match(text,/Bản nháp vẫn cần người duyệt/);
 assert.match(text,/Dòng 3.*thiếu mã trích dẫn.*Cùng mã trích dẫn có nhiều đoạn nguồn khác nhau/);
 assert.match(text,/Dòng 4.*khác đơn vị.*thiếu đơn vị phần trăm.*khác ngày chốt số liệu.*<em>25 years<\/em>.*Dòng 5.*Không thấy.*Dòng 2.*chưa xác minh/);
 assert.match(text,/đã được giới hạn/);
 assert.match(text,/khác đối tượng được ghi rõ.*khác cỡ mẫu được ghi rõ.*khác mẫu số được ghi rõ/);
 assert.equal(renderCheckpointReview(root,{}),false);
 assert.equal(root.children.length,0);
});

test('saved claim review renders attribution and exact excerpts as inert text',()=>{
 const doc={createElement:tag=>({ownerDocument:doc,tag,children:[],append(x){this.children.push(x)},replaceChildren(){this.children=[]},setAttribute(k,v){this[k]=v},addEventListener(k,v){this[k]=v},focus(){this.focused=true}})};
 const root=doc.createElement('div');
 const report={citation_audit:{warnings:[],warning_lines:0,claim_audit:{schema:'office.claim-attribution.v1',truncated:true,claims:[
  {line:2,claim_text:'<script>claim</script>',verification_status:'supported',exact_excerpts:[{source_id:'S1',text:'<img src=x>',page:3}]},
  {line:3,claim_text:'Paraphrase',verification_status:'needs_human_review',
   reasons:['same_wording_different_integer'],exact_excerpts:[{source_id:'S2',text:'Recorded 125 visits.'}]},
 ]}}};
 assert.equal(renderCheckpointReview(root,report),true);
 const content=el=>[el.textContent,...el.children.flatMap(content)];
 const text=content(root).join('|');
 assert.match(text,/Khớp nguyên văn chỉ chứng minh nguồn có đoạn đó/);
 assert.match(text,/<script>claim<\/script>.*S1.*Trang 3.*<img src=x>/);
 assert.match(text,/Có đoạn nguồn cùng cách diễn đạt nhưng ghi số khác.*S2.*Recorded 125 visits/);
 assert.match(text,/Cần người duyệt nội dung và ngữ cảnh.*Paraphrase/);
 assert.match(text,/còn nhận định chưa được liệt kê/);
});


test('claim review paginates at six and keeps reasons visible on each card',()=>{
 const doc={createElement:tag=>({ownerDocument:doc,tag,children:[],append(x){this.children.push(x)},replaceChildren(){this.children=[]},setAttribute(k,v){this[k]=v},addEventListener(k,v){this[k]=v},focus(){this.focused=true}})};
 const root=doc.createElement('div');
 const claims=Array.from({length:13},(_,i)=>({line:i+1,claim_text:'Script '+(i+1),
  verification_status:'unverifiable',reasons:['unknown_source_id','explicit_numeric_context_mismatch']}));
 assert.equal(renderCheckpointReview(root,{citation_audit:{warnings:[],claim_audit:{schema:'office.claim-attribution.v1',claims}}}),true);
 const section=root.children.at(-1), pager=section.children.find(el=>el.className==='harness-review-pager');
 const list=section.children.find(el=>el.tag==='ol'), [prev,count,next]=pager.children;
 assert.equal(list.children.length,6);
 assert.equal(count.textContent,'1–6 / 13');
 assert.ok(prev.disabled);
 assert.ok(list.children[0].children.some(el=>el.textContent.includes('Số liệu cần đối chiếu ngữ cảnh')));
 next.click();assert.equal(list.start,7);assert.equal(count.textContent,'7–12 / 13');
 next.click();assert.equal(list.children.length,1);assert.equal(count.textContent,'13 / 13');
 assert.ok(next.disabled);assert.ok(prev.focused);
 prev.click();prev.click();assert.equal(list.start,1);assert.ok(next.focused);
});


test('saved Knowledge excerpts stay local and keep original text without opening links',()=>{
 const doc={createElement:tag=>({ownerDocument:doc,tag,children:[],append(x){this.children.push(x)},replaceChildren(){this.children=[]},setAttribute(k,v){this[k]=v},addEventListener(k,v){this[k]=v},focus(){this.focused=true}})};
 const root=doc.createElement('div');
 assert.equal(renderSavedExcerpts(root,'knowledge',{scientific:{operation:'knowledge',matches:[
  {source_id:'S1',title:'Bảng số liệu',text:'74.736 <em>năm</em>',evidence_id:'ev-fixture',url:'https://example.org/draft'},
 ]}}),true);
 const entries=el=>[el,...el.children.flatMap(entries)];
 const descendants=entries(root);
 assert.equal(descendants.find(el=>el.tag==='blockquote').textContent,'74.736 <em>năm</em>');
 assert.equal(descendants.some(el=>el.tag==='a'),false);
 assert.equal(renderSavedExcerpts(root,'knowledge',{scientific:{operation:'knowledge',matches:[]}}),true);
 assert.match(root.children.at(-1).textContent,/Không tìm thấy đoạn trích/);
 assert.equal(renderSavedExcerpts(root,'native_search',{native_search:{packet:{sources:[]}}}),false);
 assert.equal(root.children.length,0);
});


test('repair triage groups saved warnings by role, preserves distinct categories and never infers approval',()=>{
 const report={citation_audit:{warning_lines:2,warnings:[{line:7,reasons:['unknown_source_id','numeric_clause_without_source_id']},{line:4,reasons:['source_missing_excerpt']}],
  claim_audit:{schema:'office.claim-attribution.v1',claim_count:4,claims:[
   {line:7,verification_status:'unverifiable',reasons:['unknown_source_id','explicit_numeric_context_mismatch']},
   {line:2,verification_status:'supported',reasons:['verbatim_clause_in_cited_excerpt']},
   {line:9,verification_status:'needs_human_review',reasons:['causal_inference_requires_review','semantic_support_not_established']},
   {line:4,verification_status:'unverifiable',reasons:['source_missing_excerpt']}]}},
  numeric_trace:{items:[{line:7,status:'numeric_context_requires_review',context_warnings:['different_statistical_comparator']},
   {line:2,status:'literal_match'}]}};
 const original=JSON.stringify(report);
 const result=repairTriage(report);
 assert.equal(result.limited,false);
 assert.deepEqual(result.groups.map(g=>[g.agent,g.lines]),[['oliver',[7]],['sofia',[7]],['kai',[4]],['eva',[7]],['leo',[7]],['hugo',[9]],['hugo',[9]]]);
 assert.equal(JSON.stringify(report),original);
 assert.equal(result.groups.some(g=>g.lines.includes(2)),false);
 assert.equal(repairTriage({citation_audit:{warnings:[]}}).limited,true);
 assert.deepEqual(repairTriage({citation_audit:{warnings:[],claim_audit:{schema:'office.claim-attribution.v1',claims:[]}},numeric_trace:{items:[]}}),{groups:[],limited:false});
});
test('repair triage remains bounded and reports omitted rows and unknown classifications',()=>{
 const rows=Array.from({length:31},(_,i)=>({line:i+1,reasons:['unknown_source_id']}));
 const result=repairTriage({citation_audit:{warning_lines:31,warnings:rows,claim_audit:{schema:'office.claim-attribution.v1',truncated:true,claims:[{line:43,verification_status:'unexpected',reasons:['future_reason']},{line:0,verification_status:'unsupported'}]}},numeric_trace:{items:[]}});
 assert.equal(result.limited,true);
 assert.deepEqual(result.groups[0].lines,Array.from({length:30},(_,i)=>i+1));
 assert.deepEqual(result.groups[1],{agent:'hugo',action:'Rà soát cảnh báo chưa phân loại',lines:[43]});
});
test('repair queue renders advisory scoped rows and clears on opening another checkpoint',()=>{
 const doc={createElement:tag=>({ownerDocument:doc,tag,children:[],append(x){this.children.push(x)},replaceChildren(){this.children=[]},setAttribute(k,v){this[k]=v},addEventListener(k,v){this[k]=v},focus(){this.focused=true}})};
 const root=doc.createElement('div');
 assert.equal(renderCheckpointReview(root,{citation_audit:{warnings:[{line:6,reasons:['unknown_source_id']}]},numeric_trace:{items:[]}}),true);
 const all=el=>[el.textContent,...el.children.flatMap(all)];
 const txt=all(root).join('|');
 assert.match(txt,/Oliver · Xác minh mã nguồn \/ trích dẫn.*Dòng cần xem: 6/);
 assert.match(txt,/Phạm vi kiểm tra chưa đầy đủ/);
 assert.match(txt,/chưa cấp quyền chạy, chưa sửa bản thảo/);
 assert.equal(renderCheckpointReview(root,{}),false);
 assert.equal(root.children.length,0);
});

test('repair evidence request only allows explicit local query and permitted specialist',()=>{
 const group={agent:'sofia',lines:[1,3,5,7,9,11,13,15,17]};
 assert.deepEqual(repairEvidenceRequest(group,'  giáo dục AI  '),{receiver:'sofia',tool:'evidence',parameters:{query:'giáo dục AI'},reason:'Rà soát bằng chứng · dòng 1, 3, 5, 7, 9, 11, 13, 15…'});
 for(const query of ['', 'x'.repeat(181),'a\nb',null])assert.equal(repairEvidenceRequest(group,query),null);
 assert.equal(repairEvidenceRequest({...group,agent:'eva'},'a'),null);
 assert.equal(repairEvidenceRequest({...group,lines:[0]},'a'),null);
 assert.equal(repairEvidenceRequest({...group,agent:'kai'},'nguồn').receiver,'kai');
});
