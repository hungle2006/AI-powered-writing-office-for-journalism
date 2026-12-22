import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import * as helpers from './public/ai-task-shared.mjs';
import {HARNESS_GOAL_LIMIT} from './public/harness-entry.mjs';
const source=(await readFile(new URL('./public/agent.mjs',import.meta.url),'utf8')).replace("import {readPending,savePending,taskRequest,trackProgress,recoveredDraft,diagnosticText,quotaHint,incompleteText,taskWaitNotice,renderDraft} from './ai-task-shared.mjs?v=4';","const {readPending,savePending,taskRequest,trackProgress,recoveredDraft,diagnosticText,quotaHint,incompleteText,taskWaitNotice,renderDraft}=helpers;").replace("import {HARNESS_GOAL_LIMIT,stageHarnessGoal} from './harness-entry.mjs?v=1';","");
const html=await readFile(new URL('./public/agent.html',import.meta.url),'utf8');
const ids=['agent-workspace','agent-status','provider','fallback','submit-task','agent-consent','agent-save-history','agent-check','refresh','prompt','task-state','task-output','result-empty','result-context','result-feedback','result-heading','result-paper','pane-result','copy','events','agent-auth','task-list','provider-note','quota','counter','task-form','agent-review','review-status','review-confirm','review-approve','review-revise','review-reject','command-status','command-metrics','command-roles','command-provider','edit-saved-draft','agent-role','handoff-draft','handoff-note','plan-in-harness','plan-in-harness-status'];
const tick=()=>new Promise(r=>setImmediate(r));
function fixture({legacyPending=null,overviewPending=null,historyPending=null,deniedAction=null,clipboard=null,enabled=true,unlimitedTasks=false,pending=null,logged=true,saved=false,overviewReady=false,recovery='unknown',runResult={status:'review',message:'unknown'}}={}){
 const make=(tag)=>({tag,value:'',checked:false,disabled:false,dataset:{},textContent:'',events:{},children:[],focus(){this.focused=true},setAttribute(n,v){this[n]=v},removeAttribute(n){delete this[n]},addEventListener(k,f){this.events[k]=f},replaceChildren(...c){this.children=c},append(...c){this.children.push(...c)},add(c){this.children.push(c)}});
 const n=Object.fromEntries(ids.map(id=>[id,make()]));n['agent-role'].value='atlas';let seq=0;const calls=[],storage=new Map(pending?[['awo-ai-account-pending-v1',pending]]:[]);
 const savedTask={request_id:'bbbbbbbb-1111-1111-1111-111111111111',title:'Saved',status:'completed',draft:'Bản nháp thử nghiệm',model:'fixture',review_sha256:'a'.repeat(64),review_decision:null};
 const counts={total:1,reserved:0,completed:1,failed:0,paused:0,review:0,waiting_approval:1,approved:0,rejected:0,revision_requested:0};
 const overview={schema:'office.command-summary.v1',scope:'saved_v1_tasks',as_of:1796300000,totals:counts,roles:['atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris'].map((role,i)=>({role,...Object.fromEntries(Object.entries(counts).map(([k,v])=>[k,i?0:v]))}))};
 const fetch=async(url,opts)=>{const d=JSON.parse(opts.body);calls.push(d);if(d.action==='ai_account_overview'&&overviewPending)await overviewPending;if(d.action==='ai_account_history'&&historyPending)await historyPending;if(d.action===deniedAction)return {ok:false,status:401,json:async()=>({error:'Cần đăng nhập'})};if(d.action==='agent_list'&&legacyPending)await legacyPending;if(d.action==='ai_account_decide')savedTask.review_decision=d.decision;const j=d.action==='status'?{user:logged?{id:'fixture'}:null}:d.action==='ai_account_status'?{enabled,freeOnly:true,code:enabled?'ready':'account_disabled',remainingRequests:unlimitedTasks?null:enabled?2:0,taskNoAppRateLimit:unlimitedTasks,approvedConnections:enabled?[{provider:'Groq',model:'test-model',connection:'one'}]:[]}:d.action==='ai_account_overview'?(overviewReady?overview:{}):d.action==='agent_list'?{tasks:[]}:d.action==='ai_account_history'?{tasks:saved?[savedTask]:[]}:d.action==='ai_account_task'?{task:saved?savedTask:null}:d.action==='ai_account_decide'?{decision:savedTask.review_decision}:d.action==='ai_account_get'?{status:typeof recovery==='function'?recovery():recovery}:runResult;return {ok:true,json:async()=>j}};
 const navigations=[], staged=[];
 const handlers={},document={getElementById:id=>n[id],querySelectorAll:()=>[],body:{dataset:{}},createElement:make,addEventListener:(k,fn)=>{handlers[k]=fn}};
 new Function('document','fetch','sessionStorage','crypto','Option','matchMedia','navigator','helpers','HARNESS_GOAL_LIMIT','stageHarnessGoal','location',source)(document,fetch,{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)},{randomUUID:()=> (++seq===1?'aaaaaaaa':'bbbbbbbb')+'-1111-1111-1111-111111111111'},function(t,v){this.text=t;this.value=v},()=>({matches:false}),{clipboard},helpers,HARNESS_GOAL_LIMIT,(owner,goal)=>{staged.push({owner,goal});return true},{assign:path=>navigations.push(path)});
 return {n,calls,storage,handlers,staged,navigations};
}
test('Agent HTML preserves history, uses approved slots and consent',()=>{for(const id of ids)assert.ok(html.includes('id="'+id+'"'),id);assert.ok(html.includes('agent.mjs?v=harness-entry-1'));assert.ok(!html.includes('value="openai"'));assert.ok(!html.includes('value="workers-ai"'));assert.ok(!source.includes("'agent_create'"))});
test('Agent permits manual resend of same task with fresh consent and a new ID',async()=>{
 let recovery='unknown';const {n,calls,storage}=fixture({recovery:()=>recovery});await tick();assert.equal(n['submit-task'].disabled,true);n.provider.value='0';n.provider.onchange();n.prompt.value='fixture';n.prompt.events.input();
 n['agent-consent'].checked=true;n['agent-consent'].events.change();assert.equal(n['submit-task'].disabled,false);await n['task-form'].onsubmit({preventDefault(){}});
 assert.equal(storage.size,1);assert.equal(n['submit-task'].disabled,true);assert.match(n['submit-task'].textContent,/có thể trùng/);
 await n['task-form'].onsubmit({preventDefault(){}});assert.equal(calls.filter(x=>x.action==='ai_account_run').length,1);
 n['agent-consent'].checked=true;n['agent-consent'].events.change();assert.equal(n['submit-task'].disabled,false);await n['task-form'].onsubmit({preventDefault(){}});
 const runs=calls.filter(x=>x.action==='ai_account_run');assert.equal(runs.length,2);assert.notEqual(runs[0].request_id,runs[1].request_id);assert.deepEqual(runs[0].payload,runs[1].payload);assert.equal(runs[0].payload.role,'atlas');assert.equal(runs[0].payload.free,true);assert.equal(runs[0].payload.consent,true);
 recovery='review';await n['agent-check'].onclick();assert.equal(storage.size,0);assert.equal(calls.filter(x=>x.action==='ai_account_run').length,2);
});
test('Agent confirmed review and reload terminal review clear the pending ID without inference replay',async()=>{
 const id='aaaaaaaa-1111-1111-1111-111111111111';
 const {n,calls,storage}=fixture({runResult:{status:'review',recorded:true,request_id:id,message:'HTTP 503'}});await tick();
 n.provider.value='0';n.provider.onchange();n.prompt.value='fixture';n.prompt.events.input();n['agent-consent'].checked=true;n['agent-consent'].events.change();await n['task-form'].onsubmit({preventDefault(){}});
 assert.equal(storage.size,0);assert.match(n['task-output'].textContent,/HTTP 503/);assert.equal(calls.filter(x=>x.action==='ai_account_get').length,0);
 const reloaded=fixture({pending:id,recovery:'review'});await tick();assert.equal(reloaded.storage.size,0);assert.equal(reloaded.calls.filter(x=>x.action==='ai_account_run').length,0);
});
test('disabled account and absent login never run inference',async()=>{for(const options of [{enabled:false},{logged:false}]){const {n,calls}=fixture(options);await tick();assert.equal(n['submit-task'].disabled,true);await n['task-form'].onsubmit({preventDefault(){}});assert.equal(calls.filter(x=>x.action==='ai_account_run').length,0)}});
test('pending ID shared with settings blocks new work on reload',async()=>{const {n,calls}=fixture({pending:'aaaaaaaa-1111-1111-1111-111111111111'});await tick();assert.equal(n['submit-task'].disabled,true);assert.equal(n['agent-check'].disabled,false);assert.equal(calls.filter(x=>x.action==='ai_account_run').length,0)});
test('history persistence is separately opt-in',async()=>{const {n,calls}=fixture();await tick();n.provider.value='0';n.provider.onchange();n.prompt.value='fixture';n.prompt.events.input();n['agent-save-history'].checked=true;n['agent-save-history'].onchange();assert.equal(n['agent-consent'].checked,false);n['agent-consent'].checked=true;n['agent-consent'].events.change();await n['task-form'].onsubmit({preventDefault(){}});assert.equal(calls.find(x=>x.action==='ai_account_run').payload.save_history,true)});
test('saved draft review requires fresh confirmation and does not dispatch AI',async()=>{const {n,calls}=fixture({saved:true,enabled:false});await tick();n['task-list'].children.find(x=>typeof x.onclick==='function').onclick();await tick();assert.equal(n['agent-review'].hidden,false);assert.equal(n['review-approve'].disabled,true);await n['review-approve'].onclick();assert.equal(calls.filter(x=>x.action==='ai_account_decide').length,0);n['review-confirm'].checked=true;n['review-confirm'].events.change();assert.equal(n['review-approve'].disabled,false);await n['review-approve'].onclick();assert.equal(calls.filter(x=>x.action==='ai_account_run').length,0);const decisions=calls.filter(x=>x.action==='ai_account_decide');assert.equal(decisions.length,1);assert.equal(decisions[0].review_sha256,'a'.repeat(64));assert.equal(n['review-status'].textContent,'Đã phê duyệt');assert.equal(n['review-approve'].disabled,true)});
test('command center renders only validated real aggregates and no inference',async()=>{const {n,calls}=fixture({overviewReady:true});await tick();assert.equal(n['command-metrics'].children.length,10);assert.equal(n['command-roles'].children.length,12);assert.equal(n['command-metrics'].children[0].children[1].textContent,'1');assert.equal(calls.filter(x=>x.action==='ai_account_run').length,0);const missing=fixture();await tick();assert.equal(missing.n['command-metrics'].children.length,0);assert.match(missing.n['command-status'].textContent,/Chưa có dữ liệu/)});

test('saved draft exposes only task ID in editor handoff link',async()=>{const {n}=fixture({saved:true});await tick();n['task-list'].children.find(x=>typeof x.onclick==='function').onclick();await tick();assert.equal(n['edit-saved-draft'].hidden,false);assert.equal(n['edit-saved-draft'].href,'./?importTask=bbbbbbbb-1111-1111-1111-111111111111#writing')});

test('all 12 roles selectable; changing role invalidates previous consent',async()=>{
 const {n,calls}=fixture();await tick();
 for(const role of ['atlas','sofia','leo','oliver','mia','noah','eva','kai','emma','luna','hugo','iris'])assert.ok(html.includes('value="'+role+'"'));
 n.provider.value='0';n.provider.onchange();n.prompt.value='fixture';n.prompt.events.input();n['agent-consent'].checked=true;n['agent-consent'].events.change();
 n['agent-role'].value='eva';n['agent-role'].onchange();assert.equal(n['agent-consent'].checked,false);
 await n['task-form'].onsubmit({preventDefault(){}});assert.equal(calls.filter(x=>x.action==='ai_account_run').length,0);
 n['agent-consent'].checked=true;n['agent-consent'].events.change();await n['task-form'].onsubmit({preventDefault(){}});
 assert.equal(calls.find(x=>x.action==='ai_account_run').payload.role,'eva');
});
test('manual saved draft handoff requires a new consent and never sends automatically',async()=>{
 const {n,calls}=fixture({saved:true});await tick();
 n['task-list'].children.find(x=>typeof x.onclick==='function').onclick();await tick();
 assert.equal(n['handoff-draft'].disabled,false);
 n['handoff-draft'].onclick();assert.match(n.prompt.value,/Bản nháp thử nghiệm/);assert.match(n.prompt.value,/chưa kiểm chứng/);
 assert.equal(n['agent-consent'].checked,false);assert.equal(calls.filter(x=>x.action==='ai_account_run').length,0);
 n['agent-role'].value='mia';n['agent-role'].onchange();n.provider.value='0';n.provider.onchange();
 n['agent-consent'].checked=true;n['agent-consent'].events.change();await n['task-form'].onsubmit({preventDefault(){}});
 const sent=calls.find(x=>x.action==='ai_account_run');assert.equal(sent.payload.role,'mia');assert.match(sent.payload.task,/Bản nháp thử nghiệm/);
});

test('unlimited task mode renders no app cap and permits a fresh approved request',async()=>{
 const {n,calls}=fixture({unlimitedTasks:true});await tick();
 assert.match(n.quota.textContent,/Không giới hạn lượt nhiệm vụ/);
 n.provider.value='0';n.provider.onchange();n.prompt.value='fixture';n.prompt.events.input();n['agent-consent'].checked=true;n['agent-consent'].events.change();
 assert.equal(n['submit-task'].disabled,false);await n['task-form'].onsubmit({preventDefault(){}});assert.equal(calls.filter(x=>x.action==='ai_account_run').length,1);
});

test('workflow opens saved output in the result reader without running inference',async()=>{
 const {n,calls,handlers}=fixture({saved:true});await tick();
 const id='bbbbbbbb-1111-1111-1111-111111111111',open=handlers['office:open-agent-draft'];let handled=false;
 open({detail:{requestId:id,owner:'wrong-owner'},preventDefault(){handled=true}});
 await tick();assert.equal(handled,false);
 open({detail:{requestId:id,owner:'fixture'},preventDefault(){handled=true}});
 await tick();assert.equal(handled,true);assert.equal(n['agent-workspace'].dataset.pane,'result');
 assert.equal(n['task-output'].children[0].textContent,'Bản nháp thử nghiệm');
 assert.equal(n['pane-result'].dataset.result,'draft');assert.equal(n['review-confirm'].checked,false);
 assert.equal(calls.filter(x=>x.action==='ai_account_task').length,1);
 assert.ok(!calls.some(x=>x.action==='ai_account_run'||x.action==='ai_account_workflow_step'));
});
test('formatted draft keeps malformed or dangerous markup as inert text',()=>{
 const createElement=tag=>({tag,textContent:'',children:[],append(x){this.children.push(x)}});
 const output={replaceChildren(...n){this.children=n}};
 helpers.renderDraft(output,'## Tựa đề\n\n- <img src=x onerror=evil()>\n- [ngoài](javascript:evil())\n\n> Nhận xét\n\n```html\n<script>x</script>\n```',{createElement});
 assert.deepEqual(output.children.map(x=>x.tag),['h3','ul','blockquote','pre']);
 assert.equal(output.children[1].children[0].textContent,'<img src=x onerror=evil()>');
 assert.equal(output.children[1].children[1].textContent,'[ngoài](javascript:evil())');
 assert.equal(output.children[3].textContent,'<script>x</script>');
});

test('copy keeps raw draft and leaves session badge intact',async()=>{
 let written='';
 const {n}=fixture({saved:true,clipboard:{writeText:async text=>{written=text}}});
 await tick();n['task-list'].children.find(x=>typeof x.onclick==='function').onclick();await tick();
 const session=n['agent-status'].textContent;
 await n['copy'].onclick();assert.equal(written,'Bản nháp thử nghiệm');
 assert.equal(n['agent-status'].textContent,session);assert.equal(n['result-feedback'].textContent,'Đã sao chép bản nháp.');
});

test('opening from history focuses the reader and marks the exact displayed task',async()=>{
 const {n,calls}=fixture({saved:true});await tick();
 const button=n['task-list'].children.find(x=>typeof x.onclick==='function');
 assert.equal(button['aria-controls'],'pane-result');
 button.onclick();assert.equal(n['result-heading'].focused,true);
 assert.equal(n['result-paper']['aria-busy'],'true');
 assert.equal(button['aria-current'],'true');
 await tick();assert.equal(n['result-paper']['aria-busy'],'false');
 assert.equal(button['aria-current'],'true');
 assert.equal(n['pane-result'].dataset.result,'draft');
 assert.equal(calls.filter(x=>x.action==='ai_account_run').length,0);
});

test('history cards communicate that a refresh is pending instead of ignoring clicks',async()=>{
 let finish;
 const {n,calls}=fixture({saved:true,legacyPending:new Promise(done=>{finish=done})});
 await tick();const card=n['task-list'].children.find(x=>typeof x.onclick==='function');
 assert.equal(n['task-list']['aria-busy'],'true');assert.equal(card.disabled,true);
 card.onclick();assert.equal(calls.filter(x=>x.action==='ai_account_task').length,0);
 finish();await tick();
 assert.equal(n['task-list']['aria-busy'],'false');assert.equal(card.disabled,false);
 card.onclick();await tick();assert.equal(n['pane-result'].dataset.result,'draft');
});


test('a decision handoff is bound to owner, role and exact goal and consumed once',async()=>{
 const {n,calls,handlers}=fixture({runResult:{status:'completed',recorded:true,text:'done'}});await tick();
 n.provider.value='0';n.provider.onchange();n.prompt.value='fixture goal';n.prompt.events.input();
 handlers['office:decision-handoff']({detail:{owner:'other',role:'atlas',goal:'fixture goal',requestId:'cccccccc-1111-1111-1111-111111111111'}});
 handlers['office:decision-handoff']({detail:{owner:'fixture',role:'atlas',goal:'fixture goal',requestId:'cccccccc-1111-1111-1111-111111111111'}});
 n['agent-consent'].checked=true;n['agent-consent'].events.change();await n['task-form'].onsubmit({preventDefault(){}});
 const run=calls.find(x=>x.action==='ai_account_run');assert.equal(run.decision_request_id,'cccccccc-1111-1111-1111-111111111111');
 assert.equal(calls.filter(x=>x.action==='ai_account_run').length,1);
});


test('the optional Harness handoff navigates with an exact local goal and never dispatches',async()=>{
 const {n,calls,staged,navigations}=fixture({enabled:false});await tick();
 n.prompt.value='Tìm nguồn và viết nháp';n.prompt.events.input();
 assert.equal(n['plan-in-harness'].disabled,false);
 n['plan-in-harness'].onclick();
 assert.deepEqual(staged,[{owner:'fixture',goal:n.prompt.value}]);
 assert.deepEqual(navigations,['./harness.html']);
 assert.equal(calls.some(x=>x.action==='ai_account_run'),false);
});


test('Agent reads overview and history concurrently only after the AI status gate',async()=>{
 let finish;
 const {n,calls}=fixture({saved:true,overviewReady:true,overviewPending:new Promise(done=>{finish=done})});
 await tick();
 const actions=calls.map(x=>x.action);
 assert.deepEqual(actions.slice(0,2),['status','ai_account_status']);
 assert.ok(actions.includes('ai_account_overview')&&actions.includes('ai_account_history'),'independent reads must overlap');
 assert.equal(n['submit-task'].disabled,true);
 finish();await tick();
 assert.equal(n['task-list']['aria-busy'],'false');
 assert.equal(n['command-metrics'].children.length,10);
 assert.equal(calls.filter(x=>['ai_account_overview','ai_account_history','agent_list'].includes(x.action)).length,3);
});

test('a denied history read hides the workspace and late overview cannot restore data',async()=>{
 let finish;
 const {n,calls}=fixture({overviewReady:true,overviewPending:new Promise(done=>{finish=done}),deniedAction:'ai_account_history'});
 await tick();
 assert.equal(n['agent-workspace'].hidden,true);
 assert.equal(n['agent-auth'].hidden,false);
 finish();await tick();
 assert.equal(n['agent-workspace'].hidden,true);
 assert.equal(n['command-metrics'].children.length,0);
 assert.equal(n['command-roles'].children.length,0);
 assert.equal(n['task-list'].children.length,0);
 assert.equal(calls.filter(x=>x.action==='agent_list').length,0);
});


test('a denied overview read blocks late history and legacy requests',async()=>{
 let finish;
 const {n,calls}=fixture({saved:true,historyPending:new Promise(done=>{finish=done}),deniedAction:'ai_account_overview'});
 await tick();
 assert.equal(n['agent-workspace'].hidden,true);
 assert.equal(n['agent-auth'].hidden,false);
 finish();await tick();
 assert.equal(n['agent-workspace'].hidden,true);
 assert.equal(n['task-list'].children.length,0);
 assert.equal(n['agent-save-history'].disabled,true);
 assert.equal(calls.filter(x=>x.action==='agent_list').length,0);
});
