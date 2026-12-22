import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import * as helpers from './public/ai-task-shared.mjs';
const source=(await readFile(new URL('./public/account-ai.mjs',import.meta.url),'utf8')).replace("import {readPending,savePending,taskRequest,trackProgress,recoveredDraft,diagnosticText,quotaHint,incompleteText} from './ai-task-shared.mjs?v=4';","const {readPending,savePending,taskRequest,trackProgress,recoveredDraft,diagnosticText,quotaHint,incompleteText}=helpers;");
const html=await readFile(new URL('./public/ai-settings.html',import.meta.url),'utf8');
const ids=['live-result','live-run','live-task','live-consent','live-check','live-refresh','live-health','live-approved','live-mode','live-save-history','live-save-wrap','primary-provider','primary-model','primary-connection','fallback-provider','fallback-model','fallback-connection','auto','free','person-name','settings-form','people'];
const flush=()=>new Promise(r=>setImmediate(r));
function fixture({pending=null,enabled=true,testSeparate=false,unlimitedTasks=false,evaluation=false,recovery='unknown',savedTask=null,runResult={status:'review',message:'unknown'}}={}){
 const nodes=Object.fromEntries(ids.map(id=>[id,{value:'',checked:false,disabled:false,dataset:{},textContent:'',events:{},addEventListener(k,f){this.events[k]=f}}]));
 Object.assign(nodes['primary-provider'],{value:'Groq'});nodes['primary-model'].value='test-model';nodes['primary-connection'].value='one';nodes['person-name'].textContent='Atlas';nodes['live-mode'].value='test';nodes.free.checked=true;nodes.auto.checked=true;
 let seq=0;const calls=[],storage=new Map(pending?[['awo-ai-account-pending-v1',pending]]:[]);
 const fetch=async(url,opts)=>{const body=JSON.parse(opts.body);calls.push(body);const j=body.action==='ai_account_status'?{enabled,freeOnly:true,code:enabled?'ready':'account_disabled',remainingRequests:unlimitedTasks?null:enabled?2:0,taskNoAppRateLimit:unlimitedTasks,testSeparate,testEnabled:testSeparate,testNoAppRateLimit:testSeparate,approvedConnections:!evaluation&&(enabled||testSeparate)?[{provider:'Groq',model:'test-model',connection:'one'}]:[],...(evaluation?{approvedTestConnections:[{provider:'Groq',model:'test-model',connection:'one'}]}:{})}:body.action==='ai_account_get'?{status:typeof recovery==='function'?recovery():recovery}:body.action==='ai_account_task'?{task:savedTask}:runResult;return {ok:true,json:async()=>j}};
 new Function('document','fetch','sessionStorage','crypto','helpers',source)({getElementById:id=>nodes[id]},fetch,{getItem:k=>storage.get(k),setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)},{randomUUID:()=> (++seq===1?'aaaaaaaa':'bbbbbbbb')+'-1111-1111-1111-111111111111'},helpers);
 return {nodes,calls,storage};
}
test('HTML activates only the session account UI with matching IDs',()=>{for(const id of ids)assert.ok(html.includes('id="'+id+'"'),id);assert.ok(html.includes('account-ai.mjs?v=settings-flow-1'));assert.ok(!html.includes('id="live-token"'));assert.ok(!html.includes('src="./live-ai.mjs'))});
test('ready requires approved slot, consent, and resets consent on editing',async()=>{const {nodes:n,calls}=fixture();await flush();assert.equal(n['live-run'].disabled,true);n['live-consent'].checked=true;n['live-consent'].events.change();assert.equal(n['live-run'].disabled,false);n['primary-model'].value='unapproved';n['settings-form'].events.input();assert.equal(n['live-consent'].checked,false);n['live-consent'].checked=true;n['live-consent'].events.change();assert.equal(n['live-run'].disabled,true);await n['live-run'].events.click();assert.equal(calls.length,1)});
test('ambiguous request can be checked and manually resubmitted with fresh consent and ID',async()=>{
 let recovery='unknown';const {nodes:n,calls,storage}=fixture({recovery:()=>recovery});await flush();
 n['live-consent'].checked=true;n['live-consent'].events.change();await n['live-run'].events.click();
 assert.equal(n['live-run'].disabled,true);assert.equal(storage.get('awo-ai-account-pending-v1'),'aaaaaaaa-1111-1111-1111-111111111111');assert.match(n['live-run'].textContent,/có thể trùng/);
 await n['live-run'].events.click();assert.equal(calls.filter(x=>x.action==='ai_account_run').length,1);
 n['live-consent'].checked=true;n['live-consent'].events.change();assert.equal(n['live-run'].disabled,false);await n['live-run'].events.click();
 const runs=calls.filter(x=>x.action==='ai_account_run');assert.equal(runs.length,2);assert.notEqual(runs[0].request_id,runs[1].request_id);assert.deepEqual(runs[0].payload,runs[1].payload);
 recovery='review';await n['live-check'].events.click();assert.equal(storage.size,0);assert.equal(n['live-run'].disabled,true);assert.equal(calls.filter(x=>x.action==='ai_account_run').length,2);
});
test('reload with account disabled never sends inference',async()=>{const {nodes:n,calls}=fixture({pending:'aaaaaaaa-1111-1111-1111-111111111111',enabled:false});await flush();assert.equal(n['live-run'].disabled,true);assert.equal(n['live-check'].disabled,false);await n['live-run'].events.click();assert.equal(calls.length,1)});
test('reload auto-checks terminal review but keeps unknown and reserved available for manual resend',async()=>{
 for(const recovery of ['review','unknown','reserved']){
  const {nodes:n,calls,storage}=fixture({pending:'aaaaaaaa-1111-1111-1111-111111111111',recovery});await flush();
  assert.equal(storage.size,recovery==='review'?0:1);assert.equal(n['live-run'].disabled,true);
  n['live-consent'].checked=true;n['live-consent'].events.change();assert.equal(n['live-run'].disabled,false);
  assert.equal(calls.filter(x=>x.action==='ai_account_get').length,1);assert.equal(calls.filter(x=>x.action==='ai_account_run').length,0);
 }
});
test('confirmed terminal review unlocks immediately, preserves partial and diagnostics',async()=>{
 const {nodes:n,calls,storage}=fixture({runResult:{status:'review',recorded:true,request_id:'aaaaaaaa-1111-1111-1111-111111111111',message:'Token limit',partial_text:'Nội dung một phần',diagnostic:{code:'token_limit',http_status:200,finish_reason:'length',elapsed_ms:1200,usage:{completion_tokens:50}}}});
 await flush();n['live-consent'].checked=true;n['live-consent'].events.change();await n['live-run'].events.click();
 assert.match(n['live-result'].textContent,/CHƯA HOÀN CHỈNH/);assert.match(n['live-result'].textContent,/Finish: length/);assert.match(n['live-result'].textContent,/Nội dung một phần/);assert.equal(storage.size,0);assert.equal(n['live-run'].disabled,true);
 assert.equal(calls.filter(x=>x.action==='ai_account_get').length,0);assert.equal(calls.filter(x=>x.action==='ai_account_run').length,1);
});
test('unconfirmed result is checked without automatic replay and retains diagnostics',async()=>{
 const {nodes:n,calls,storage}=fixture({recovery:'review',runResult:{status:'review',recorded:false,message:'Token limit',partial_text:'Nội dung một phần',diagnostic:{code:'token_limit',http_status:200}}});
 await flush();n['live-consent'].checked=true;n['live-consent'].events.change();await n['live-run'].events.click();
 assert.match(n['live-result'].textContent,/Nội dung một phần/);assert.match(n['live-result'].textContent,/token_limit/);assert.equal(storage.size,0);assert.equal(calls.filter(x=>x.action==='ai_account_get').length,1);assert.equal(calls.filter(x=>x.action==='ai_account_run').length,1);
});
test('reload recovers saved partial from owner-scoped task without inference',async()=>{
 const id='aaaaaaaa-1111-1111-1111-111111111111';
 const {nodes:n,calls}=fixture({pending:id,recovery:'review',savedTask:{request_id:id,status:'review',draft:'restored partial'}});
 await flush();assert.match(n['live-result'].textContent,/restored partial/);assert.match(n['live-result'].textContent,/CHƯA HOÀN CHỈNH/);
 assert.equal(calls.filter(x=>x.action==='ai_account_run').length,0);
});

test('shared progress is bounded, owner request-specific and cancellable',async()=>{
 const id='fixture-id', rendered=[], reads=[], timers=[];
 let current=true;
 const stop=helpers.trackProgress(id,async value=>{reads.push(value);return {task:{request_id:id,status:'reserved',draft:'part'}}},value=>rendered.push(value),()=>current,{schedule:(fn,ms)=>{assert.equal(ms,4000);timers.push(fn);return timers.length},cancel:()=>{}});
 assert.equal(reads.length,0);await timers.shift()();assert.deepEqual(rendered,['part']);
 current=false;await timers.shift()();assert.equal(reads.length,1);stop();
});
test('shared progress stops at 50 reads without scheduling new inference',async()=>{
 const timers=[];let reads=0;
 const stop=helpers.trackProgress('id',async()=>{reads++;return {task:{request_id:'different',status:'reserved',draft:'private'}}},()=>assert.fail('wrong task'),()=>true,{schedule:fn=>{timers.push(fn);return 1},cancel:()=>{}});
 while(timers.length)await timers.shift()();
 assert.equal(reads,50);stop();
});

test('unchanged checkpoint skips rendering, changed checkpoint remains visible',async()=>{
 const timers=[],rendered=[],drafts=['part','part','part 2','part 2'];
 const stop=helpers.trackProgress('id',async()=>({task:{request_id:'id',status:'reserved',draft:drafts.shift()}}),text=>rendered.push(text),()=>true,{schedule:fn=>{timers.push(fn);return 1},cancel:()=>{}});
 for(let i=0;i<4;i++)await timers.shift()();
 assert.deepEqual(rendered,['part','part 2']);stop();
});

test('test mode remains available with exhausted task quota, task mode stays locked',async()=>{
 const {nodes:n,calls,storage}=fixture({enabled:false,testSeparate:true,runResult:{status:'paused',reservation:'test_rate_limited',message:'cooldown'}});
 await flush();n['live-consent'].checked=true;n['live-consent'].events.change();assert.equal(n['live-run'].disabled,false);
 n['live-mode'].value='task';n['live-mode'].events.change();n['live-task'].value='fixture';n['live-consent'].checked=true;n['live-consent'].events.change();assert.equal(n['live-run'].disabled,true);
 n['live-mode'].value='test';n['live-mode'].events.change();n['live-consent'].checked=true;n['live-consent'].events.change();await n['live-run'].events.click();
 assert.equal(calls.filter(x=>x.action==='ai_account_run').length,1);assert.equal(storage.size,0);
});

test('open connection tests report no app cap and require new manual consent',async()=>{const {nodes:n,calls,storage}=fixture({enabled:false,testSeparate:true,runResult:{status:'completed',provider:'Groq',model:'test-model',text:'OK'}});await flush();assert.match(n['live-health'].textContent,/không giới hạn lượt từ website/);for(let i=0;i<3;i++){n['live-consent'].checked=true;n['live-consent'].events.change();assert.equal(n['live-run'].disabled,false);await n['live-run'].events.click();assert.equal(storage.size,0);assert.equal(n['live-run'].disabled,true)}assert.equal(calls.filter(x=>x.action==='ai_account_run').length,3)});

test('unlimited tasks work in settings without a numeric remaining count',async()=>{
 const {nodes:n,calls}=fixture({enabled:true,testSeparate:true,unlimitedTasks:true,runResult:{status:'completed',provider:'Groq',model:'test-model',text:'OK'}});
 await flush();assert.match(n['live-health'].textContent,/Nhiệm vụ AI không giới hạn/);
 n['live-mode'].value='task';n['live-mode'].events.change();n['live-task'].value='fixture';n['live-consent'].checked=true;n['live-consent'].events.change();
 assert.equal(n['live-run'].disabled,false);await n['live-run'].events.click();assert.equal(calls.find(x=>x.action==='ai_account_run').payload.mode,'task');
});

test('evaluation-only connection is visibly test-only and never permits real task',async()=>{const {nodes:n,calls}=fixture({enabled:false,testSeparate:true,evaluation:true,runResult:{status:'completed',provider:'Groq',model:'test-model',text:'OK'}});await flush();assert.match(n['live-approved'].textContent,/Chỉ kiểm tra mẫu/);n['live-consent'].checked=true;n['live-consent'].events.change();assert.equal(n['live-run'].disabled,false);n['live-mode'].value='task';n['live-mode'].events.change();n['live-task'].value='fixture';n['live-consent'].checked=true;n['live-consent'].events.change();assert.equal(n['live-run'].disabled,true);await n['live-run'].events.click();assert.equal(calls.filter(x=>x.action==='ai_account_run').length,0)});

test('shared Cloud task transport preserves statuses, paths, and never replays',async()=>{
 const data={action:'ai_account_run',payload:{mode:'task'}},calls=[];
 const opts={timeout:null,withStatus:true,fallback:'Không kết nối được'};
 const fetch=async(url,request)=>{calls.push([url,request]);return {ok:false,status:401,json:async()=>({error:'Cần đăng nhập'})}};
 await assert.rejects(helpers.taskRequest(fetch,'/api/cloud',data,opts),e=>e.status===401&&e.message==='Cần đăng nhập');
 assert.equal(calls.length,1);assert.equal(calls[0][0],'/api/cloud');assert.equal(calls[0][1].signal,undefined);
 assert.equal(calls[0][1].credentials,'same-origin');assert.deepEqual(JSON.parse(calls[0][1].body),data);
 await assert.rejects(helpers.taskRequest(fetch,'./api/cloud',data,{...opts,withStatus:false,timeout:195000}),e=>e.status===undefined&&e.message==='Cần đăng nhập');
 assert.equal(calls.length,2);assert.equal(calls[1][0],'./api/cloud');assert.ok(calls[1][1].signal instanceof AbortSignal);
 for(const withStatus of [false,true]){
  await assert.rejects(helpers.taskRequest(async()=>({ok:true,status:200,json:async()=>[]}),'/api/cloud',data,{...opts,withStatus}),e=>e.message==='Máy chủ chưa trả dữ liệu hợp lệ.'&&e.status===(withStatus?200:undefined));
 }
 let attempts=0;
 await assert.rejects(helpers.taskRequest(async()=>{attempts++;throw Object.assign(Error(),{name:'AbortError'})},'/api/cloud',data,opts),/Hết thời gian chờ/);
 assert.equal(attempts,1);
});
test('shared pending storage stays fail-closed when blocked or invalid',()=>{
 const unavailable=()=>{throw Error('blocked')};
 assert.equal(helpers.readPending(unavailable),null);assert.doesNotThrow(()=>helpers.savePending(unavailable,'fixture'));
 assert.equal(helpers.readPending(()=>({getItem:()=>'<invalid>'})),null);
});
