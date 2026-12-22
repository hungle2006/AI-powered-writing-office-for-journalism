import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {taskWaitNotice,TASK_WAIT_NOTICE_SECONDS} from './public/ai-task-shared.mjs';
const src=(await readFile(new URL('./public/workflow-ui.mjs',import.meta.url),'utf8')).replace("import {taskWaitNotice} from './ai-task-shared.mjs?v=4';",'');
const html=await readFile(new URL('./public/agent.html',import.meta.url),'utf8');
const agentSrc=await readFile(new URL('./public/agent.mjs',import.meta.url),'utf8');
const ids=['workflow-lossless-row','workflow-lossless','workflow-science-record','workflow-science-load','workflow-science-project','workflow-science-operation','workflow-science-query','workflow-panel','workflow-status','workflow-refresh','workflow-goal','workflow-short','workflow-full','workflow-roles','workflow-cost','workflow-consent','workflow-create','workflow-list','workflow-stages','workflow-progress-box','workflow-progress-text','workflow-progress','workflow-run-consent','workflow-next','workflow-preview','workflow-input','decision-local','decision-status','decision-clef','decision-clef-consent','decision-modal','decision-modal-resume','decision-modal-consent','decision-center','decision-summary','decision-plan','decision-warnings','decision-audit','decision-save','decision-history','decision-history-list','decision-single','decision-reasoning','decision-reasoning-consent','decision-review','decision-review-label','decision-auto','decision-apply'];
const roles=['atlas','sofia','leo','noah','oliver','kai','mia','eva','emma','luna','hugo','iris'];
const owner='fixture-owner',wid='cccccccc-1111-1111-1111-111111111111';
function fixture({failure=false,stored=false,disabled=false,clefEnabled=false,clefStatus,modalEnabled=false,modalConfigured=false,modalPending=false,modalPollResults=[],decisionOwnerChanged=false,interruption=null,cohereSlot=null,cohereTaskAllowed,providers=["Groq"],testProviders=["Groq","Cohere"],scheduleNotice=taskWaitNotice,delayedStage=null,storedDecision=null,intelligenceResult=null,compactContext=false}={}){
 const make=(tag='')=>({tag,children:[],events:{},dataset:{},value:'',checked:false,disabled:false,hidden:false,textContent:'',addEventListener(k,f){this.events[k]=f},setAttribute(k,v){this[k]=v},append(...c){this.children.push(...c)},replaceChildren(...c){this.children=c.flatMap(x=>x.tag==='fragment'?x.children:[x])},add(x){this.children.push(x)},get options(){return this.children}});
 const n=Object.fromEntries(ids.map(id=>[id,make()])),calls=[],events={};
 const slot=role=>({provider:'Groq',model:'fixture',connection:'vault-'+role+'-primary',has_key:true,approved_until:Math.floor(Date.now()/1000)+3600});
 const stage=role=>({role,request_id:'stage-'+role,status:'pending',has_draft:false,decision:null,primary:slot(role),fallback:null,auto:false,revision:1});
 let dispatched=false,decisionDispatched=false,pollIndex=0;
 let workflow=stored?{workflow_id:wid,goal:'saved',stages:[{...stage('atlas'),status:'completed',has_draft:true,decision:storedDecision},stage('mia')]}:null;
 const fetch=async(url,opts)=>{const d=JSON.parse(opts.body);calls.push(d);let r;
  if(d.action==='ai_account_workflow_list')r={enabled:!disabled,owner_id:owner,compact_context:compactContext,workflows:workflow?[workflow]:[]};
  else if(d.action==='ai_account_vault_list')r={enabled:true,owner_id:owner,providers,testProviders,roles:roles.map(role=>({role,primary:role==="mia"&&cohereSlot==="primary"?{...slot(role),provider:"Cohere",task_allowed:cohereTaskAllowed}:slot(role),revision:1,auto:role==="mia"&&cohereSlot==="fallback",fallback:role==="mia"&&cohereSlot==="fallback"?{...slot(role),provider:"Cohere",connection:"vault-mia-fallback"}:null}))};
  else if(d.action==='ai_account_decision_status')r={localEnabled:true,semanticEnabled:true,protocol:'office.p11.v2',clefEnabled,clefStatus,modalEnabled,modalConfigured,modalPending};
  else if(d.action==='ai_account_decision'){assert.equal(opts.signal,undefined);decisionDispatched=true;r=d.engine==='modal'&&modalPollResults.length?{status:'pending',source:'modal',advisory:true}:{status:'ready',source:d.engine,advisory:true,roles:['atlas','mia','emma'],...(intelligenceResult?{intelligence:intelligenceResult}:{})}}
  else if(d.action==='ai_account_decision_poll'){assert.equal(opts.signal,undefined);r=modalPollResults[pollIndex++]||{status:'ready',source:'modal',advisory:true,roles:['atlas','mia','emma']}}
  else if(d.action==='list')r={projects:[{id:'project-fixture',topic:'Research',revision:2}]};
  else if(d.action==='get')r={project:{id:'project-fixture',revision:2,scientific_records:[{record_id:'record-fixture',operation:'statistics',project_revision:1}]}};
  else if(d.action==='status')r={user:{id:(dispatched&&interruption==='account_changed')||(decisionDispatched&&decisionOwnerChanged)?'another-owner':owner}};
  else if(d.action==='ai_account_workflow_create'){workflow={workflow_id:wid,goal:d.goal,stages:d.roles.map(stage)};r={workflow}}
  else if(d.action==='ai_account_workflow_get'){if(dispatched&&interruption==='read_failed')throw Error('Cloud chưa phản hồi');r={workflow}}
  else if(d.action==='ai_account_workflow_preview')r={status:'ready',request_id:d.request_id,input_sha256:'a'.repeat(64),primary:slot('atlas'),prompt:'Dữ liệu bước '+d.request_id};
  else if(d.action==='ai_account_workflow_step'){
   assert.equal(d.input_sha256,'a'.repeat(64));assert.equal(opts.signal,undefined);dispatched=true;if(delayedStage)await delayedStage;
   const s=workflow.stages.find(x=>x.request_id===d.request_id);
   s.status=interruption==='pending'?'pending':interruption==='reserved'?'reserved':failure?'review':'completed';s.has_draft=s.status==='completed';
   if(interruption)throw new DOMException('Timed out','AbortError');
   r={status:s.status,workflow};
  }
  else if(d.action==='ai_account_task')r={task:{request_id:d.request_id,status:'completed',draft:'saved draft'}};
  else throw Error(d.action);
  return {ok:true,json:async()=>JSON.parse(JSON.stringify(r))};
 };
 const doc={getElementById:id=>n[id],createElement:make,createDocumentFragment:()=>make('fragment'),addEventListener(k,f){events[k]=f},dispatchEvent(e){events.last=e;return false},hidden:false};
 new Function('document','window','fetch','crypto','Option','taskWaitNotice',src)(doc,{addEventListener(k,f){events[k]=f}},fetch,{randomUUID:()=>wid},function(t,v){this.text=t;this.value=v},scheduleNotice);
 return {n,calls,events};
}
test('workflow controls and script are connected',()=>{for(const id of ids)assert.ok(html.includes('id="'+id+'"'),id);assert.doesNotMatch(html, /<script type="module" src="\.\/workflow-ui\.mjs\?v=[^"]+">/);assert.match(agentSrc,/import\('\.\/workflow-ui\.mjs\?v=[^']+'\)/);assert.doesNotMatch(html, /id="decision-jev(?:-consent)?"/);assert.ok(!/localStorage|sessionStorage/.test(src))});
async function authorize(n){
 await n['workflow-preview'].onclick();assert.equal(n['workflow-input'].hidden,false);assert.match(n['workflow-input'].textContent,/Dữ liệu bước/);
 assert.equal(n['workflow-next'].disabled,true);n['workflow-run-consent'].checked=true;n['workflow-run-consent'].onchange();await n['workflow-next'].onclick();
}
test('plan and exact step consent; each next step needs a new preview once',async()=>{
 const {n,calls}=fixture();await n['workflow-refresh'].onclick();n['workflow-goal'].value='test goal';n['workflow-goal'].oninput();
 assert.equal(n['workflow-create'].disabled,true);n['workflow-consent'].checked=true;n['workflow-consent'].onchange();await n['workflow-create'].onclick();
 n['workflow-run-consent'].checked=true;n['workflow-run-consent'].onchange();assert.equal(n['workflow-next'].disabled,true);
 assert.equal(calls.filter(x=>x.action==='ai_account_workflow_step').length,0);
 for(const id of ['atlas','sofia','mia','eva','emma']) {
  await authorize(n);
  assert.equal(calls.filter(x=>x.action==='ai_account_workflow_step').at(-1).request_id,'stage-'+id);
  assert.equal(n['workflow-next'].disabled,true);
 }
 assert.equal(calls.filter(x=>x.action==='ai_account_workflow_step').length,5);
});
test('review stops chain and does not retry',async()=>{
 const {n,calls}=fixture({failure:true});await n['workflow-refresh'].onclick();n['workflow-goal'].value='goal';n['workflow-consent'].checked=true;n['workflow-consent'].onchange();await n['workflow-create'].onclick();await authorize(n);
 assert.equal(calls.filter(x=>x.action==='ai_account_workflow_step').length,1);assert.equal(n['workflow-preview'].disabled,true);
});
test('saved workflow reload is read-only until exact next-step consent',async()=>{
 const {n,calls}=fixture({stored:true});await n['workflow-refresh'].onclick();n['workflow-list'].value=wid;await n['workflow-list'].onchange();
 assert.equal(n['workflow-next'].disabled,true);assert.equal(calls.filter(x=>x.action==='ai_account_workflow_step').length,0);
 await authorize(n);
 assert.deepEqual(calls.filter(x=>x.action==='ai_account_workflow_step').map(x=>x.request_id),['stage-mia']);
});
test('disabled server does not create plan or call AI',async()=>{
 const {n,calls}=fixture({disabled:true});await n['workflow-refresh'].onclick();n['workflow-goal'].value='goal';n['workflow-consent'].checked=true;n['workflow-consent'].onchange();await n['workflow-create'].onclick();
 assert.equal(n['workflow-create'].disabled,true);assert.ok(!calls.some(d=>['ai_account_workflow_create','ai_account_workflow_step','ai_account_decision'].includes(d.action)));
});

test('test-only provider blocks plan creation for primary or fallback',async()=>{
 for(const cohereSlot of ['primary','fallback']){
  const {n,calls}=fixture({cohereSlot});await n['workflow-refresh'].onclick();n['workflow-goal'].value='goal';n['workflow-goal'].oninput();n['workflow-consent'].checked=true;n['workflow-consent'].onchange();
  assert.equal(n['workflow-create'].disabled,true);assert.match(n['workflow-cost'].textContent,/mia/);assert.match(n['workflow-roles'].children[6].children[1].children[1].textContent,/Cohere · chỉ kiểm tra mẫu/);
  await n['workflow-create'].onclick();assert.ok(!calls.some(x=>x.action==='ai_account_workflow_create'));
 }
});
test('explicit task capability unlocks configured provider',async()=>{
 const {n}=fixture({cohereSlot:'primary',providers:['Groq','Cohere']});await n['workflow-refresh'].onclick();n['workflow-goal'].value='goal';n['workflow-goal'].oninput();n['workflow-consent'].checked=true;n['workflow-consent'].onchange();assert.equal(n['workflow-create'].disabled,false);
});


test('lost response reconciles a completed stage once without resending',async()=>{
 const {n,calls}=fixture({stored:true,interruption:'completed'});
 await n['workflow-refresh'].onclick();n['workflow-list'].value=wid;await n['workflow-list'].onchange();
 const before=calls.length;
 await authorize(n);
 assert.match(n['workflow-status'].textContent,/đã có bản nháp/);
 assert.deepEqual(calls.slice(before).map(x=>x.action),['ai_account_workflow_preview','status','ai_account_workflow_step','ai_account_workflow_get','status']);
 assert.equal(n['workflow-next'].disabled,true);
});
test('lost response holds unknown, reserved and unverified workflows without resending',async()=>{
 for(const interruption of ['pending','reserved','read_failed','account_changed']){
  const {n,calls}=fixture({stored:true,interruption});
  await n['workflow-refresh'].onclick();n['workflow-list'].value=wid;await n['workflow-list'].onchange();
  await authorize(n);
  assert.deepEqual(calls.filter(x=>x.action==='ai_account_workflow_step').map(x=>x.request_id),['stage-mia']);
  assert.equal(n['workflow-preview'].disabled,true);
  assert.equal(n['workflow-next'].disabled,true);
  assert.match(n['workflow-status'].textContent,interruption==='account_changed'?/Tài khoản đã thay đổi/:/không tự gửi lại/);
  if(interruption==='account_changed')assert.equal(n['workflow-stages'].children.length,0);
 }
});

test('local decision only suggests roles; no paid GPU dispatch',async()=>{const {n,calls}=fixture();await n['workflow-refresh'].onclick();n['workflow-goal'].value='rewrite';n['workflow-goal'].oninput();assert.equal(n['decision-modal'].disabled,true);await n['decision-local'].onclick();assert.match(n['workflow-cost'].textContent,/3 bước/);assert.equal(n['workflow-create'].disabled,true);assert.deepEqual(calls.filter(x=>x.action==='ai_account_decision').map(x=>x.engine),['local']);assert.ok(!calls.some(x=>x.action==='ai_account_workflow_create'||x.action==='ai_account_workflow_step'))});

test('Clef requires explicit data consent, has no paid consent or auto execution',async()=>{const {n,calls}=fixture({clefEnabled:true});await n['workflow-refresh'].onclick();n['workflow-goal'].value='nghiên cứu';n['workflow-goal'].oninput();assert.equal(n['decision-clef'].disabled,true);n['decision-clef-consent'].checked=true;n['decision-clef-consent'].onchange();assert.equal(n['decision-clef'].disabled,false);await n['decision-clef'].onclick();assert.equal(n['decision-clef-consent'].checked,false);assert.equal(n['workflow-create'].disabled,true);const d=calls.find(x=>x.action==='ai_account_decision');assert.equal(d.engine,'clef');assert.equal(d.free,true);assert.equal(d.clef_consent,true);assert.equal(d.expected_owner,owner);assert.ok(d.request_id);assert.equal(d.paid_consent,undefined);assert.ok(!calls.some(x=>x.action==='ai_account_workflow_create'||x.action==='ai_account_workflow_step'))});
test('expired Clef permission is explained without dispatch or disabling local advice',async()=>{
 const {n,calls}=fixture({clefStatus:'approval_expired'});
 await n['workflow-refresh'].onclick();
 n['workflow-goal'].value='Nghiên cứu';n['workflow-goal'].oninput();
 assert.match(n['decision-status'].textContent,/Clef-Flash.*hết hạn/);
 assert.equal(n['decision-clef-consent'].disabled,true);
 assert.equal(n['decision-clef'].disabled,true);
 await n['decision-clef'].onclick();
 assert.ok(!calls.some(x=>x.action==='ai_account_decision'));
 assert.equal(n['decision-local'].disabled,false);
});
test('Clef disabled does not dispatch, editing goal revokes its consent',async()=>{const {n,calls}=fixture();await n['workflow-refresh'].onclick();n['workflow-goal'].value='goal';n['workflow-goal'].oninput();assert.equal(n['decision-clef'].disabled,true);await n['decision-clef'].onclick();assert.ok(!calls.some(x=>x.action==='ai_account_decision'));const c=fixture({clefEnabled:true});await c.n['workflow-refresh'].onclick();c.n['workflow-goal'].value='goal';c.n['workflow-goal'].oninput();c.n['decision-clef-consent'].checked=true;c.n['decision-clef-consent'].onchange();c.n['workflow-goal'].value='different';c.n['workflow-goal'].oninput();assert.equal(c.n['decision-clef'].disabled,true)});

test('Modal separate GPU consent; no automatic fallback or workflow execution',async()=>{
 const {n,calls}=fixture({clefEnabled:true,modalEnabled:true,modalConfigured:true});await n['workflow-refresh'].onclick();n['workflow-goal'].value='research';n['workflow-goal'].oninput();
 assert.equal(n['decision-modal'].disabled,true);n['decision-clef-consent'].checked=true;n['decision-clef-consent'].onchange();assert.equal(n['decision-modal'].disabled,true);
 n['decision-modal-consent'].checked=true;n['decision-modal-consent'].onchange();assert.equal(n['decision-modal'].disabled,false);await n['decision-modal'].onclick();assert.equal(n['decision-modal-consent'].checked,false);assert.equal(n['workflow-create'].disabled,true);
 const d=calls.filter(x=>x.action==='ai_account_decision');assert.equal(d.length,1);assert.equal(d[0].engine,'modal');assert.equal(d[0].modal_consent,true);assert.equal(d[0].free,undefined);assert.ok(d[0].request_id);assert.ok(!calls.some(x=>x.action==='ai_account_workflow_create'||x.action==='ai_account_workflow_step'));
});
test('Modal configured but disabled; edits revoke consent',async()=>{
 const f=fixture({modalConfigured:true});await f.n['workflow-refresh'].onclick();f.n['workflow-goal'].value='goal';f.n['workflow-goal'].oninput();assert.equal(f.n['decision-modal'].disabled,true);await f.n['decision-modal'].onclick();assert.ok(!f.calls.some(x=>x.action==='ai_account_decision'));
 const c=fixture({modalEnabled:true,modalConfigured:true});await c.n['workflow-refresh'].onclick();c.n['workflow-goal'].value='goal';c.n['workflow-goal'].oninput();c.n['decision-modal-consent'].checked=true;c.n['decision-modal-consent'].onchange();c.n['workflow-goal'].value='changed';c.n['workflow-goal'].oninput();assert.equal(c.n['decision-modal'].disabled,true);
});

test('local and consented Clef suggestions work without orchestration; paid and execution remain gated',async()=>{
 const {n,calls}=fixture({disabled:true,clefEnabled:true,modalEnabled:true,modalConfigured:true});
 await n['workflow-refresh'].onclick();n['workflow-goal'].value='Viết lại lời mở đầu';n['workflow-goal'].oninput();
 assert.equal(n['decision-local'].disabled,false);assert.equal(n['decision-clef'].disabled,true);
 await n['decision-local'].onclick();
 assert.match(n['decision-status'].textContent,/Chỉ gợi ý; bộ điều phối chưa bật/);
 await n['decision-clef'].onclick();n['decision-clef-consent'].checked=true;n['decision-clef-consent'].onchange();
 assert.equal(n['decision-clef'].disabled,false);await n['decision-clef'].onclick();
 assert.match(n['decision-status'].textContent,/Clef-Flash đề xuất/);
 n['decision-modal-consent'].checked=n['workflow-consent'].checked=true;n['workflow-consent'].onchange();
 for(const id of ['decision-modal','workflow-create','workflow-preview','workflow-next'])assert.equal(n[id].disabled,true,id);
 assert.deepEqual(calls.filter(d=>d.action==='ai_account_decision').map(d=>[d.engine,d.expected_owner,d.clef_consent,d.free]),[['local',owner,undefined,undefined],['clef',owner,true,true]]);
 assert.ok(!calls.some(d=>d.action==='ai_account_vault_list'||d.action==='ai_account_workflow_create'||d.action==='ai_account_workflow_step'));
});

test('owner change discards advisory output and revokes readiness with orchestration off',async()=>{
 const {n,calls}=fixture({disabled:true,clefEnabled:true,decisionOwnerChanged:true});
 await n['workflow-refresh'].onclick();n['workflow-goal'].value='Viết lại';n['workflow-goal'].oninput();
 await n['decision-local'].onclick();
 assert.match(n['decision-status'].textContent,/Tài khoản đã thay đổi/);
 assert.doesNotMatch(n['decision-status'].textContent,/đề xuất:/);
 assert.equal(n['decision-local'].disabled,true);assert.equal(n['decision-clef-consent'].disabled,true);
 await n['decision-local'].onclick();assert.equal(calls.filter(d=>d.action==='ai_account_decision').length,1);
});

test('pagehide clears suggestion readiness and consent with orchestration off',async()=>{
 const {n,events}=fixture({disabled:true,clefEnabled:true});
 await n['workflow-refresh'].onclick();n['workflow-goal'].value='Viết lại';n['workflow-goal'].oninput();
 n['decision-clef-consent'].checked=true;n['decision-clef-consent'].onchange();assert.equal(n['decision-clef'].disabled,false);
 events.pagehide();
 assert.equal(n['decision-local'].disabled,true);assert.equal(n['decision-clef'].disabled,true);assert.equal(n['decision-clef-consent'].checked,false);
});

test('Cohere with an unapproved live slot stays disabled even if the provider is enabled',async()=>{
 const {n,calls}=fixture({cohereSlot:'primary',providers:['Groq','Cohere'],cohereTaskAllowed:false});
 await n['workflow-refresh'].onclick();
 n['workflow-goal'].value='goal';n['workflow-goal'].oninput();
 n['workflow-consent'].checked=true;n['workflow-consent'].onchange();
 assert.equal(n['workflow-create'].disabled,true);
 assert.match(n['workflow-roles'].children[6].children[1].children[1].textContent,/Cohere · model chưa được bật/);
 assert.ok(!calls.some(x=>x.action==='ai_account_workflow_create'));
});

test('a late workflow stage warns without cancelling, replaying or starting the next agent',async()=>{
 let release,notify,scheduledMs;const pending=new Promise(resolve=>{release=resolve});
 const {n,calls}=fixture({stored:true,delayedStage:pending,scheduleNotice:(role,render)=>taskWaitNotice(role,render,{schedule:(fn,ms)=>{notify=fn;scheduledMs=ms;return 1},cancel:()=>{}})});
 await n['workflow-refresh'].onclick();n['workflow-list'].value=wid;await n['workflow-list'].onchange();
 await n['workflow-preview'].onclick();n['workflow-run-consent'].checked=true;n['workflow-run-consent'].onchange();
 const running=n['workflow-next'].onclick();
 assert.equal(scheduledMs,TASK_WAIT_NOTICE_SECONDS.mia*1000);
 assert.deepEqual(Object.keys(TASK_WAIT_NOTICE_SECONDS).sort(),[...roles].sort());
 notify();assert.match(n['workflow-status'].textContent,/vẫn đang xử lý/);
 assert.equal(n['workflow-next'].disabled,true);
 assert.equal(calls.filter(x=>x.action==='ai_account_workflow_step').length,1);
 release();await running;
 assert.match(n['workflow-status'].textContent,/bản nháp|hoàn tất/i);
 assert.equal(calls.filter(x=>x.action==='ai_account_workflow_step').length,1);
});

test('the stage draft button opens the shared result without executing a provider',async()=>{
 const {n,calls,events}=fixture({stored:true});
 await n['workflow-refresh'].onclick();n['workflow-list'].value=wid;await n['workflow-list'].onchange();
 const button=n['workflow-stages'].children[0].children.find(el=>el.tag==='button');
 assert.equal(button['aria-controls'],'pane-result');button.onclick();
 assert.equal(events.last.type,'office:open-agent-draft');
 assert.deepEqual(events.last.detail,{requestId:'stage-atlas',owner});
 assert.ok(!calls.some(x=>x.action==='ai_account_workflow_step'||x.action==='ai_account_task'));
});

test('workflow counts only confirmed saved drafts in progress',async()=>{
 const {n}=fixture({stored:true});
 await n['workflow-refresh'].onclick();n['workflow-list'].value=wid;await n['workflow-list'].onchange();
 assert.equal(n['workflow-progress-box'].hidden,false);
 assert.equal(n['workflow-progress'].value,1);assert.equal(n['workflow-progress'].max,2);
 assert.equal(n['workflow-progress-text'].textContent,'1 / 2 bước đã có bản nháp');
});

test('workflow shows a Vietnamese review decision without starting work',async()=>{
 const {n,calls}=fixture({stored:true,storedDecision:'revision_requested'});
 await n['workflow-refresh'].onclick();n['workflow-list'].value=wid;await n['workflow-list'].onchange();
 const row=n['workflow-stages'].children[0];
 assert.match(row.children[1].textContent,/Yêu cầu sửa/);
 assert.ok(!row.children[1].textContent.includes('revision_requested'));
 assert.equal(n['workflow-next'].disabled,true);
 assert.ok(!calls.some(x=>x.action==='ai_account_workflow_step'));
});


test('Decision Center renders proposal safely, clears on edits and never starts inference',async()=>{
 const intelligenceResult={version:'office-decision-1.1.0',intent:{label:'<img src=x onerror=alert(1)>',complexity:{level:1,label:'Simple'}},lead:'emma',confidence:{score:.88},audit:{source:'local',model:'office-decision-1.1.0',status:'ready',timestamp:1796807000,decisionId:'a'.repeat(64)},metrics:{latencyMs:1},plan:{outputTokenCeiling:4096,quota:{status:'available',remainingRequests:5},steps:[{role:'atlas',position:1,route:{primary:null},dependsOn:[],completionCriteria:['Bản nháp cần duyệt']}]},selectionReason:'Theo nhiệm vụ',warnings:[],needsReview:false};
 const {n,calls}=fixture({intelligenceResult});await n['workflow-refresh'].onclick();n['workflow-goal'].value='Dịch email';n['workflow-goal'].oninput();await n['decision-local'].onclick();
 assert.equal(n['decision-center'].hidden,false);assert.equal(n['decision-summary'].children[0].children[1].textContent,intelligenceResult.intent.label);
 assert.equal(n['decision-plan'].children.length,1);assert.equal(n['decision-audit'].children.length,1);
 assert.ok(!calls.some(x=>['ai_account_workflow_create','ai_account_workflow_step'].includes(x.action)));
 n['workflow-goal'].value='Mục tiêu khác';n['workflow-goal'].oninput();assert.equal(n['decision-center'].hidden,true);
 await n['workflow-refresh'].onclick();assert.equal(n['decision-audit'].children.length,0);
});


test('single-Agent handoff stays blocked until an uncertain proposal is reviewed and applied',async()=>{
 const d=JSON.parse(await readFile(new URL('../../tests/decision/proposal.json',import.meta.url),'utf8')).intelligence;
 d.plan.steps=d.plan.steps.filter(s=>s.role==='emma');d.needsReview=true;
 const {n,calls}=fixture({intelligenceResult:d});await n['workflow-refresh'].onclick();n['workflow-goal'].value='Làm tốt hơn';n['workflow-goal'].oninput();await n['decision-local'].onclick();
 assert.equal(n['decision-apply'].disabled,true);assert.equal(n['decision-single'].disabled,true);
 n['decision-review'].checked=true;n['decision-review'].onchange();assert.equal(n['decision-apply'].disabled,false);assert.equal(n['decision-single'].disabled,true);
 n['decision-apply'].onclick();assert.equal(n['decision-single'].disabled,false);
 assert.ok(!calls.some(c=>['ai_account_run','ai_account_workflow_create','ai_account_workflow_step'].includes(c.action)));
});

test('scientific project context is optional and bound to the exact preview',async()=>{
 const {n,calls}=fixture({stored:true});await n['workflow-refresh'].onclick();n['workflow-list'].value=wid;await n['workflow-list'].onchange();
 await n['workflow-science-load'].onclick();n['workflow-science-project'].value='project-fixture';n['workflow-science-operation'].value='knowledge';n['workflow-science-query'].value='research';
 await authorize(n);
 const preview=calls.filter(x=>x.action==='ai_account_workflow_preview').at(-1),step=calls.filter(x=>x.action==='ai_account_workflow_step').at(-1);
 assert.deepEqual(preview.scientific_context,{id:'project-fixture',revision:2,operation:'knowledge',query:'research'});
 assert.deepEqual(step.scientific_context,preview.scientific_context);
});

test('saved scientific result can be selected without replaying tools or model before consent',async()=>{
 const {n,calls}=fixture({stored:true});await n['workflow-refresh'].onclick();n['workflow-list'].value=wid;await n['workflow-list'].onchange();
 await n['workflow-science-load'].onclick();n['workflow-science-project'].value='project-fixture';await n['workflow-science-project'].onchange();
 n['workflow-science-operation'].value='record';n['workflow-science-record'].value='record-fixture';
 await n['workflow-preview'].onclick();assert.equal(calls.filter(x=>x.action==='ai_account_workflow_step').length,0);
 n['workflow-run-consent'].checked=true;n['workflow-run-consent'].onchange();await n['workflow-next'].onclick();
 assert.deepEqual(calls.filter(x=>x.action==='ai_account_workflow_step').at(-1).scientific_context,{id:'project-fixture',revision:2,operation:'record',record_id:'record-fixture'});
});


test('lossless handoff is opt-in and mode changes revoke the exact preview',async()=>{
 const {n,calls}=fixture({stored:true,compactContext:true});
 await n['workflow-refresh'].onclick();n['workflow-list'].value=wid;await n['workflow-list'].onchange();
 assert.equal(n['workflow-lossless'].checked,false);assert.equal(n['workflow-lossless-row'].hidden,false);
 await n['workflow-preview'].onclick();
 assert.equal(calls.find(x=>x.action==='ai_account_workflow_preview').context_mode,undefined);
 n['workflow-run-consent'].checked=true;n['workflow-run-consent'].onchange();
 n['workflow-lossless'].checked=true;n['workflow-lossless'].onchange();
 assert.equal(n['workflow-next'].disabled,true);
 assert.equal(n['workflow-input'].hidden,true);
 assert.equal(calls.filter(x=>x.action==='ai_account_workflow_step').length,0);
 await authorize(n);
 assert.equal(calls.filter(x=>x.action==='ai_account_workflow_preview').at(-1).context_mode,'lossless');
 assert.equal(calls.find(x=>x.action==='ai_account_workflow_step').context_mode,'lossless');
});


test('Modal asynchronous decision sends once and only reads the pending result',async()=>{
 const {n,calls}=fixture({modalEnabled:true,modalConfigured:true,modalPollResults:[{status:'pending',source:'modal',advisory:true},{status:'ready',source:'modal',advisory:true,roles:['atlas','mia','emma']}]});
 await n['workflow-refresh'].onclick();n['workflow-goal'].value='fixture';n['workflow-goal'].oninput();n['decision-modal-consent'].checked=true;n['decision-modal-consent'].onchange();
 await n['decision-modal'].onclick();const requests=calls.filter(d=>d.action==='ai_account_decision'||d.action==='ai_account_decision_poll');
 assert.deepEqual(requests.map(d=>d.action),['ai_account_decision','ai_account_decision_poll','ai_account_decision_poll']);assert.equal(requests[0].modal_async,true);
 assert.ok(requests.slice(1).every(d=>d.goal==='fixture'&&d.expected_owner===owner&&!d.modal_consent&&!d.request_id));
 assert.equal(n['decision-modal-resume'].hidden,true);assert.equal(n['workflow-create'].disabled,true);
});
test('Reload pending Modal receipt offers read-only resume, never a new decision',async()=>{
 const {n,calls}=fixture({modalEnabled:true,modalPending:true,modalConfigured:true,modalPollResults:[{status:'ready',source:'modal',advisory:true,roles:['atlas','mia','emma']}]});
 await n['workflow-refresh'].onclick();n['workflow-goal'].value='fixture';n['workflow-goal'].oninput();
 assert.equal(n['decision-modal-resume'].hidden,false);assert.equal(n['decision-modal-resume'].disabled,false);assert.equal(n['decision-modal'].disabled,true);
 await n['decision-modal-resume'].onclick();assert.equal(calls.filter(d=>d.action==='ai_account_decision').length,0);assert.equal(calls.filter(d=>d.action==='ai_account_decision_poll').length,1);
});
