import test from 'node:test';import assert from 'node:assert/strict';
import {readyNodes,latestByRole,stateLabel} from './public/harness-state.mjs';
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
