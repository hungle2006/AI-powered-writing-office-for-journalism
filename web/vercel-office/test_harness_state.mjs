import test from 'node:test';import assert from 'node:assert/strict';
import {describeStreamFailure,readyNodes,latestByRole,stateLabel,hasProgressingNodes,hasCurrentBackgroundClaim,samePollView,workflowOptionLabel} from './public/harness-state.mjs';
test('dependency readiness uses recorded completion, priority and cooperative control',()=>{const n=(id,state,deps=[],priority=0)=>({task_id:id,state,input:{deps,priority}});const wf={control:'queued',nodes:[n('a','computing'),n('b','waiting_dependency',['a']),n('c','queued',[],9),n('d','retryable_error')]};assert.deepEqual(readyNodes(wf).map(n=>n.task_id),['c']);wf.nodes[0].state='completed';assert.deepEqual(readyNodes(wf).map(n=>n.task_id),['c','b']);wf.control='cancelled';assert.deepEqual(readyNodes(wf),[]);assert.match(stateLabel('completed'),/ghi nhận/)});
test('office states reject invalid snapshots and do not invent progress',()=>{assert.equal(latestByRole({}),null);const t={agent_id:'leo',state:'computing',timestamp:100,task_id:'stats',workflow_id:'fixture',goal:'fixture'};const s={schema:'office.harness-overview.v1',as_of:101,tasks:[t,{...t,state:'completed',timestamp:99}]};assert.equal(latestByRole(s).leo.state,'computing');assert.equal(latestByRole(s).leo.progress,undefined);assert.equal(latestByRole({...s,tasks:[{...t,state:'fake_live'}]}),null)});

import {createOfficeMotion,hasCurrentClaim} from './public/office-harness-motion.mjs';
test('office animation separates checkpoints, ambient activity, replay and stale claims',()=>{
 const roles={sofia:{state:'researching',timestamp:100},mia:{state:'waiting_approval',timestamp:101},
  eva:{state:'reviewing',timestamp:-200},leo:{state:'computing',timestamp:102},iris:{state:'completed',timestamp:100}};
 const motion=createOfficeMotion(roles,101,500);
 assert.equal(motion('sofia',{},500).active,true);
 assert.equal(motion('sofia',{},15500).source,'stale');
 assert.match(motion('mia').label,/Chờ xác nhận/);
 assert.match(motion('iris').label,/Đã ghi nhận kết quả/);
 for(const id of ['mia','eva','leo','iris','atlas'])assert.equal(motion(id).active,false);
 assert.equal(motion('eva').source,'stale');
 assert.equal(motion('atlas').source,'ambient');
 assert.equal(motion('mia',{started:true,running:true,active:'mia'}).source,'replay');
 assert.equal(motion('sofia',{started:true,running:true,active:'mia'}).active,false);
 assert.equal(hasCurrentClaim(roles.sofia,340),false);
 assert.equal(createOfficeMotion(roles,339,500)('sofia',{},1500).active,false);
});

import {missingDraftEvidence} from './public/harness-state.mjs';
test('assisted no-match hides Mia readiness until there is evidence in the original dependency',()=>{
 const search={task_id:'native_search',state:'completed',tool:'native_search',input:{deps:[]},
  result:{native_search:{packet:{sources:[]}}}};
 const mia={task_id:'assisted_draft',kind:'model',state:'waiting_dependency',input:{id:'assisted_draft',deps:['native_search']}};
 const wf={control:'queued',execution_policy:{mode:'assisted'},nodes:[search,mia]};
 assert.equal(missingDraftEvidence(wf,mia),true);
 assert.deepEqual(readyNodes(wf),[]);
 const newSource={...search,task_id:'other',result:{native_search:{packet:{sources:[{evidence_id:'test'}]}}}};
 wf.nodes.push(newSource);
 assert.equal(missingDraftEvidence(wf,mia),true,'Unapproved/unlinked source does not unblock the old draft');
 search.result=newSource.result;
 assert.deepEqual(readyNodes(wf),[mia]);
});

import {criticalPathDepth} from './public/harness-state.mjs';

const task=(task_id,deps=[],priority=0,state='queued')=>({task_id,state,input:{deps,priority}});
test('critical depth ranks only ready work of the same explicit priority, without mutating workflow',()=>{
 const workflow={control:'queued',nodes:[task('a'),task('b'),task('long'),task('next',['long']),task('last',['next']),task('urgent',[],9)]};
 const serialized=JSON.stringify(workflow);
 assert.deepEqual(readyNodes(workflow).map(n=>n.task_id),['urgent','long','a','b']);
 assert.deepEqual(readyNodes({...workflow,nodes:[...workflow.nodes].reverse()}).map(n=>n.task_id),['urgent','long','a','b']);
 assert.deepEqual([...criticalPathDepth(workflow)].sort(),[['a',1],['b',1],['last',1],['long',3],['next',2],['urgent',1]]);
 assert.equal(JSON.stringify(workflow),serialized);
});

test('critical-path hints ignore impossible branches, completed work and expired controls',()=>{
 const done=task('search',[],0,'completed');
 const blocked=task('failed',[],0,'failed');
 const w={control:'queued',nodes:[done,blocked,task('b'),task('join',['search','failed','b']),task('tail',['join']),task('a')]};
 assert.deepEqual(readyNodes(w).map(n=>n.task_id),['a','b']);
 assert.equal(criticalPathDepth(w).has('search'),false);
 assert.equal(criticalPathDepth(w).has('join'),false);
 assert.deepEqual(readyNodes({...w,execution_policy:{expired:true}}),[]);
 for(const control of ['paused','cancelled'])assert.deepEqual(readyNodes({...w,control}),[]);
});

test('malformed graphs cannot promote blocked work',()=>{
 let w={control:'queued',nodes:[task('safe'),task('blocked',['unknown'])]};
 assert.equal(criticalPathDepth(w).size,0);
 assert.deepEqual(readyNodes(w).map(x=>x.task_id),['safe']);
 w={control:'queued',nodes:[task('safe'),task('a',['b']),task('b',['a'])]};
 assert.equal(criticalPathDepth(w).size,0);
 assert.deepEqual(readyNodes(w).map(x=>x.task_id),['safe']);
});


test('polling observes active work and compares only checkpoint view revisions',()=>{
 const view={workflow_id:'work',version:1,state:'queued',control:'queued',
  execution_policy:{expired:false},nodes:[{task_id:'a',version:2,state:'writing'}]};
 assert.equal(hasProgressingNodes(null),false);
 assert.equal(hasProgressingNodes(view),true);
 for(const state of ['idle','queued','waiting_dependency','waiting_approval','paused','retryable_error','failed','cancelled','completed']){
  assert.equal(hasProgressingNodes({nodes:[{state}]}),false,state);
 }
 assert.equal(samePollView(view,structuredClone(view)),true);
 assert.equal(samePollView(view,{...view,events:[{type:'event'}]}),true);
 for(const change of [
  {workflow_id:'other'},{version:2},{state:'completed'},{control:'paused'},
  {execution_policy:{expired:true}},{nodes:[]},{nodes:[{...view.nodes[0],task_id:'b'}]},
  {nodes:[{...view.nodes[0],version:3}]},{nodes:[{...view.nodes[0],state:'completed'}]}
 ]) assert.equal(samePollView(view,{...view,...change}),false);
});


test('an approved background step remains observable, but is not offered for re-preview',()=>{
 const bg={...task('bg',[],0,'waiting_approval'),background_expires_at:100};
 const other=task('independent',[],0,'queued');
 const wf={control:'queued',nodes:[bg,other]};
 assert.equal(hasProgressingNodes(wf),true);
 assert.deepEqual(readyNodes(wf).map(n=>n.task_id),['independent']);
 const expired={...wf,nodes:[{...bg,background_expires_at:undefined},other]};
 assert.equal(hasProgressingNodes(expired),false);
 assert.deepEqual(readyNodes(expired).map(n=>n.task_id),['bg','independent']);
});

test('background indicator follows only the current active Worker claim',()=>{
 for(const state of ['computing','analyzing','researching','writing','reviewing']){
  const event={state,dispatch:'background',claim_version:3};
  const node={state,version:3,events:[event]};
  assert.equal(hasCurrentBackgroundClaim(node),true,state);
  assert.equal(hasCurrentBackgroundClaim({...node,version:4}),false);
  assert.equal(hasCurrentBackgroundClaim({...node,version:4,events:[event,{state}]}),false);
  assert.equal(hasCurrentBackgroundClaim({...node,state:'retryable_error'}),false);
 }
 assert.equal(hasCurrentBackgroundClaim({state:'computing',events:[{state:'computing',dispatch:'background'}]}),true);
 assert.equal(hasCurrentBackgroundClaim({state:'completed',events:[{state:'completed',dispatch:'background'}]}),false);
 assert.equal(hasCurrentBackgroundClaim({state:'writing',events:[{state:'reviewing',dispatch:'background'}]}),false);
 assert.equal(hasCurrentBackgroundClaim(null),false);
});

test('workflow options distinguish saved controls from opened execution receipts',()=>{
 const row={workflow_id:'selected',goal:'Fixture',priority:0,control:'queued'};
 assert.equal(workflowOptionLabel(row,null),'Fixture · Đã lưu · P0');
 assert.equal(workflowOptionLabel(row,{workflow_id:'other',state:'completed'}),'Fixture · Đã lưu · P0');
 assert.equal(workflowOptionLabel(row,{workflow_id:'selected',state:'completed'}),'Fixture · Đã ghi nhận kết quả · P0');
 assert.equal(workflowOptionLabel(row,{workflow_id:'selected',state:'retryable_error'}),'Fixture · Cần kiểm tra trước khi chạy mới · P0');
 assert.equal(workflowOptionLabel({...row,control:'paused'},null),'Fixture · Tạm dừng · P0');
 assert.equal(workflowOptionLabel({...row,control:'cancelled'},null),'Fixture · Đã dừng · P0');
});

test('saved Gemini stream failure distinguishes handshake, in-stream code and unknown cause',()=>{
 const make=diagnostic=>({kind:'model',state:'retryable_error',result:{diagnostic}});
 const base={provider:'Google Gemini',code:'stream_error',http_status:200};
 assert.equal(describeStreamFailure(make({...base,stream_error_http_code:503,stream_error_status:'UNAVAILABLE'})),
  'HTTP 200 chỉ xác nhận đã mở luồng. Gemini báo lỗi trong luồng: HTTP 503 · UNAVAILABLE. Bản nháp chưa hoàn tất; không tự gửi lại.');
 assert.match(describeStreamFailure(make({...base,stream_error_http_code:429,stream_error_status:'RESOURCE_EXHAUSTED'})),/HTTP 429 · RESOURCE_EXHAUSTED/);
 assert.match(describeStreamFailure(make(base)),/Biên nhận không có mã lỗi gốc/);
 assert.doesNotMatch(describeStreamFailure(make({...base,stream_error_http_code:200,stream_error_status:'raw upstream secret'})),/secret|trong luồng: HTTP 200/);
 assert.equal(describeStreamFailure({...make(base),state:'completed'}),'');
 assert.equal(describeStreamFailure({...make(base),kind:'tool'}),'');
 assert.equal(describeStreamFailure(make({...base,code:'timeout'})),'');
 assert.equal(describeStreamFailure(make({...base,provider:'Groq'})),'');
});

import {freeRuntimeRows} from './public/harness-state.mjs';
test('Free Only configuration rows never infer platform health or paid fallback',()=>{
 const live=freeRuntimeRows({enabled:true,render_arxiv:true,background_model_primary_only:true,modalEnabled:true});
 const unknown=freeRuntimeRows({enabled:'true',render_arxiv:1,background_model_primary_only:'yes'});
 assert.equal(live.length,9);
 assert.match(live[0].state,/Đã bật điều phối/);
 assert.match(live[0].detail,/cần duyệt/);
 assert.match(live[1].state,/Đã cấu hình/);
 assert.match(unknown[1].state,/Chưa bật/);
 assert.match(unknown[0].detail,/chưa cho phép/);
 assert.deepEqual(live.slice(2),unknown.slice(2));
 assert.ok(live.every(row=>!('url' in row)&&!('dispatch' in row)&&!('remaining' in row)));
});

test('secondary Clef distinguishes approval from health and candidate services stay disconnected',()=>{
 const get=(decision)=>freeRuntimeRows({},decision).find(row=>row.label.includes('Clef')).state;
 assert.equal(get({clefStatus:'approval_expired',clefEnabled:true}),'Hết hạn phê duyệt');
 assert.equal(get({clefStatus:'ready',clefEnabled:true}),'Có phê duyệt Free Only');
 for(const decision of [undefined,{clefStatus:'ready'},{clefStatus:'ready',clefEnabled:'true'},{clefEnabled:true},{clefStatus:'unavailable'}])
  assert.equal(get(decision),'Chưa đủ điều kiện');
 const rows=freeRuntimeRows({appwrite:true,fermyon:true});
 for(const name of ['Appwrite','Fermyon'])
  assert.equal(rows.find(row=>row.label.startsWith(name)).state,'Chưa tích hợp');
});

test('maintenance is distinct and cannot look like provider health',()=>{
 const modal=freeRuntimeRows({modal_maintenance:true,modalEnabled:true}).find(row=>row.label==='Modal Jeeves');
 assert.equal(modal.state,'Đang bảo trì');
 assert.match(modal.detail,/Không gọi/);
});

test('Modal Browser Workers are distinct from Jeeves and never inferred active',()=>{
 for(const catalogue of [{}, {modal_maintenance:true,modalEnabled:true,modal_browser_ready:true}]){
  const rows=freeRuntimeRows(catalogue,{modalStatus:'ready',modalEnabled:true});
  const browser=rows.find(row=>row.label==='Modal · 2 Browser Worker');
  assert.equal(browser?.state,'Chưa nối vào Harness');
  assert.match(browser.detail,/Không định tuyến/);
  assert.notEqual(rows.find(row=>row.label==='Modal Jeeves').state,browser.state);
 }
});
