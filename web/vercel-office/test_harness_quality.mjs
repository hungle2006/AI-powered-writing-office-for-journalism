import test from 'node:test';
import assert from 'node:assert/strict';
import {verifiedPublicationBytes} from "./public/scientific-download.mjs";
import {renderQuality,renderRevisionDiff} from './public/harness-quality.mjs';
test('scope selection requires a fresh preview and explicit owner approval; quoted evidence is inert',async()=>{
 const nodes=[];
 globalThis.document={createElement(tag){const n={tag,children:[],listeners:{},value:'',append(...v){this.children.push(...v);},replaceChildren(...v){this.children=v;},focus(){document.activeElement=this;},setAttribute(k,v){this[k]=v;},addEventListener(k,f){this.listeners[k]=f;},add(v){this.children.push(v);if(!this.value)this.value=v.value;}};nodes.push(n);return n;}};
 globalThis.Option=class{constructor(text,value){this.textContent=text;this.value=value;}};
 try{
  const host=document.createElement('div'),calls=[];
  renderQuality(host,{review_id:'review',quality:{gates:[{name:'Claim-Evidence',status:'HUMAN_REVIEW_REQUIRED',checked_scope:'literal',not_checked:['meaning'],issue_ids:['stale','issue-1','issue-1']},{name:'Unknown references',status:'INCOMPLETE',checked_scope:'none',not_checked:[],issue_ids:['foreign']}],issues:[{issue_id:'issue-1',paragraph_id:'p0002',line:3,reason:'wrong_number',severity:'WARNING',assigned_agent:'eva'}]},evidence_packet:{items:[{evidence_id:'ev-1',title:'Saved source',excerpt:'<script>untrusted</script>',excerpt_sha256:'abc'}]}},
   {valid:()=>true,run:fn=>fn(),preview:async data=>{calls.push(data);return {workflow_version:2,scope_sha256:'scope',scope:{expected_draft_sha256:'draft',paragraphs:[{paragraph_id:'p0002',sha256:'part',text:'Original paragraph'}]}};},create:async data=>calls.push(data)});
  const preview=nodes.find(n=>n.tag==='button'&&n.textContent==='Xem phạm vi bản vá'),save=nodes.find(n=>n.tag==='button'&&n.textContent==='Lưu bước sửa vào Harness');
  const checks=nodes.filter(n=>n.type==='checkbox'),[issue,evidence,consent]=checks;
  assert.equal(save.disabled,true);assert.equal(consent.disabled,true);assert.equal(calls.length,0);
  const jumps=nodes.filter(n=>n.tag==='button'&&n.textContent.startsWith('Đến vấn đề'));
  assert.equal(jumps.length,1);
  const [jump]=jumps;
  assert.equal(jump.type,'button');
  jump.onclick();
  assert.equal(document.activeElement,issue);
  assert.equal(Boolean(issue.checked),false);
  assert.equal(calls.length,0);
  issue.checked=evidence.checked=true;await preview.onclick();
  assert.deepEqual(calls[0],{review_id:'review',agent_id:'mia',issue_ids:['issue-1'],paragraph_ids:['p0002'],evidence_ids:['ev-1']});
  assert.equal(save.disabled,true);consent.checked=true;consent.onchange();assert.equal(save.disabled,false);
  evidence.checked=false;evidence.listeners.change();assert.equal(save.disabled,true);assert.equal(consent.checked,false);
  evidence.checked=true;await preview.onclick();consent.checked=true;consent.onchange();await save.onclick();
  assert.equal(calls.at(-1).scope_sha256,'scope');assert.equal(calls.at(-1).version,2);
  assert.equal(nodes.some(n=>n.textContent==='<script>untrusted</script>'),true);
  assert.equal(nodes.some(n=>n.tag==='script'),false);
 }finally{delete globalThis.document;delete globalThis.Option;}
});

test('revised draft export requires the current checked revision and one local confirmation',async()=>{
 const {renderRevisedDraftDownload}=await import('./public/harness-quality.mjs');
 const {createHash}=await import('node:crypto');
 const make=tag=>({tag,children:[],append(...v){this.children.push(...v);}});
 globalThis.document={createElement:make};
 try{
  const host=make('section'),files=[];
  const text='Bản nháp 🧪\r\n\r\n12 quan sát [ev-demo].\u2028Chưa xuất bản.\r\n';
  const sha=createHash('sha256').update(text).digest('hex');
  const node={task_id:'repair_1',version:3,state:'completed',result:{text,revision:{result_draft_sha256:sha}}};
  const report={draft_id:'repair_1',review_id:'repair_1',draft_version:3,review_version:3,
   quality:{draft_sha256:sha,publication_approved:false}};
  let current=true;
  const actions={valid:()=>current,run:fn=>fn(),download:file=>files.push(file)};
  renderRevisedDraftDownload(host,node,{...report,draft_version:2},actions);
  renderRevisedDraftDownload(host,node,{...report,quality:{...report.quality,draft_sha256:'0'.repeat(64)}},actions);
  assert.equal(host.children.length,0);
  function mount(revision){
   const view=make('section');
   renderRevisedDraftDownload(view,revision,report,actions);
   const check=view.children[0].children.find(n=>n.tag==='label').children[0];
   const button=view.children[0].children.find(n=>n.tag==='button');
   return {check,button};
  }
  const {check,button}=mount(node);
  assert.equal(button.disabled,true);
  await button.onclick();
  assert.deepEqual(files,[]);
  check.checked=true;check.onchange();
  assert.equal(button.disabled,false);
  current=false;
  await assert.rejects(button.onclick(),/Checkpoint/);
  assert.deepEqual(files,[]);
  current=true;
  const changed=mount({...node,result:{...node.result,text:text+'Đã đổi.'}});
  changed.check.checked=true;changed.check.onchange();
  await assert.rejects(changed.button.onclick(),/Checkpoint/);
  assert.deepEqual(files,[]);
  await button.onclick();
  assert.deepEqual(files,[{filename:'manuscript-revised-draft.md',mime:'text/markdown;charset=utf-8',content:text}]);
  assert.equal(button.disabled,true);
  assert.equal(check.checked,false);
  assert.equal(report.quality.publication_approved,false);
 }finally{delete globalThis.document;}
});

test('revision comparison follows server paragraph IDs for BOM and Python-only whitespace',()=>{
 const make=tag=>({tag,children:[],append(...v){this.children.push(...v);}});
 globalThis.document={createElement:make};
 try{
  // Python paragraphs keeps a BOM and skips NEL / information separators.
  for(const [prefix,id] of [['\ufeff','p0002'],['\u0085\u001c','p0001']]){
   const host=make('section'),replacement='Đoạn sửa 🧪 [ev-demo].';
   renderRevisionDiff(host,{input:{repair:{paragraphs:[{paragraph_id:id,text:'Bản gốc'}]}},
    result:{text:prefix+'\r\n\r\n'+replacement+'\r\n\r\nĐoạn kế tiếp',
     revision:{unselected_content_preserved:true}}});
   const parts=host.children[0].children.filter(n=>n.tag==='pre').map(n=>n.textContent);
   assert.deepEqual(parts,['Bản gốc',replacement]);
  }
 }finally{delete globalThis.document;}
});

test('publication download verifies exact bytes for text and binary, rejects incomplete or changed receipts',async()=>{
 const {createHash}=await import('node:crypto');
 const sha=bytes=>createHash('sha256').update(bytes).digest('hex');
 const text='Bản thảo [S1]\r\nHai khoảng cách.\t\n\n';
 const binary=Buffer.from([0,1,127,128,255]);
 const plain={content:text,sha256:sha(text)};
 const encoded={content_base64:binary.toString('base64'),sha256:sha(binary)};
 assert.deepEqual(Buffer.from(await verifiedPublicationBytes(plain)),Buffer.from(text));
 assert.deepEqual(Buffer.from(await verifiedPublicationBytes(encoded)),binary);
 const allBytes=Buffer.from(Array.from({length:128*1024},(_,i)=>i%256));
 assert.deepEqual(Buffer.from(await verifiedPublicationBytes({content_base64:allBytes.toString('base64'),sha256:sha(allBytes)})),allBytes);

 await assert.rejects(verifiedPublicationBytes({...plain,content:text+' '}),/không khớp mã kiểm tra/);
 await assert.rejects(verifiedPublicationBytes({...encoded,content_base64:'!!'}),/dữ liệu tệp/);
 await assert.rejects(verifiedPublicationBytes({...plain,content_base64:'AA=='}),/dữ liệu tệp/);
 await assert.rejects(verifiedPublicationBytes({...plain,sha256:''}),/Biên nhận/);
 await assert.rejects(verifiedPublicationBytes({content:'',sha256:sha('')}),/dữ liệu tệp/);
});

test('saved quality access keeps archived results readable and repair mutations fenced',async()=>{
 const {createQualityAccess}=await import('./public/harness-quality.mjs');
 assert.equal(typeof createQualityAccess,'function');
 const node={task_id:'repair_1',version:3,state:'completed'};
 for(const policy of [{control:'paused'}, {control:'cancelled'}, {control:'queued',execution_policy:{expired:true}}, {control:'queued'}]){
  const shown={workflow_id:'flow',version:5,nodes:[node],...policy};
  const live={current:shown,owner:'session',controlBusy:false};let connected=true;
  const access=createQualityAccess(shown,node,'session',()=>live,()=>connected);
  assert.equal(access.read(),true);
  assert.equal(access.write(),policy.control==='queued'&&!policy.execution_policy?.expired);
  live.controlBusy=true;assert.equal(access.write(),false);live.controlBusy=false;
  live.current={...shown,version:6};assert.equal(access.read(),false);assert.equal(access.write(),false);
  live.current={...shown,nodes:[{...node,state:'running'}]};assert.equal(access.read(),false);
  live.current=shown;live.owner='other';assert.equal(access.read(),false);
  live.owner='session';connected=false;assert.equal(access.read(),false);
 }
});

test('read-only quality shows issues and evidence without repair actions, and still exports the confirmed revision',async()=>{
 const {renderRevisedDraftDownload}=await import('./public/harness-quality.mjs');
 const {createHash}=await import('node:crypto');
 const all=[],make=tag=>{const n={tag,children:[],append(...v){this.children.push(...v);},
  setAttribute(k,v){this[k]=v;},focus(){document.activeElement=this;}};all.push(n);return n;};
 globalThis.document={createElement:make};
 try{
  const text='Bản nháp đã sửa 🧪\r\n\r\n12 quan sát.\r\n';
  const sha=createHash('sha256').update(text).digest('hex');
  const node={task_id:'repair_1',version:3,state:'completed',result:{text,revision:{result_draft_sha256:sha}}};
  const report={draft_id:node.task_id,review_id:node.task_id,draft_version:3,review_version:3,
   quality:{draft_sha256:sha,publication_approved:false,gates:[{name:'Nguồn',status:'WARNING',checked_scope:'literal',
   not_checked:[],issue_ids:['issue']}],issues:[{issue_id:'issue',line:2,reason:'nguồn',paragraph_id:'p0001',
   assigned_agent:'eva',severity:'WARNING',evidence_references:['ev-1']}]},
   evidence_packet:{items:[{evidence_id:'ev-1',excerpt:'Đoạn đã lưu.',excerpt_sha256:'x'}]}};
  const denied=()=>assert.fail('read-only view performed a write');
  const host=make('section'),root=renderQuality(host,report,{valid:denied,run:denied,preview:denied,create:denied},{readOnly:true});
  assert.equal(all.some(x=>x.textContent==='Đoạn đã lưu.'),true);
  assert.equal(all.some(x=>x.tag==='input'||x.tag==='select'),false);
  assert.equal(all.some(x=>x.textContent==='Lưu bước sửa vào Harness'),false);
  all.find(x=>x.textContent==='Đến vấn đề').onclick();
  assert.equal(document.activeElement.role,'group');
  const files=[];
  renderRevisedDraftDownload(root,node,report,{valid:()=>true,run:fn=>fn(),download:file=>files.push(file)});
  const check=all.find(x=>x.type==='checkbox'),button=all.find(x=>x.textContent==='Tải Markdown (.md)');
  await button.onclick();assert.equal(files.length,0);
  check.checked=true;check.onchange();await button.onclick();
  assert.equal(files.length,1);assert.equal(files[0].content,text);assert.equal(check.checked,false);
 }finally{delete globalThis.document;}
});
