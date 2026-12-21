import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
import worker,{dispatch} from './worker-google.mjs';
const a='a@example.invalid',b='b@example.invalid',ta='a'.repeat(64),tb='b'.repeat(64);
function setup(){
 const sql=new DatabaseSync(':memory:');sql.exec('PRAGMA foreign_keys=ON');
 for(const n of ['schema.sql','migration-google-contract.sql','migration-ai-ledger.sql','migration-devices.sql','migration-ai-tasks.sql','migration-ai-reviews.sql','migration-ai-vault.sql','migration-ai-workflows.sql'])sql.exec(readFileSync(new URL(n,import.meta.url),'utf8'));
 const db={prepare(s){return {bind(...args){return {async first(){return sql.prepare(s).get(...args)||null},async all(){return {results:sql.prepare(s).all(...args)}},async run(){return {meta:{changes:Number(sql.prepare(s).run(...args).changes)}}}}}}},async batch(stmts){sql.exec('BEGIN');try{const results=[];for(const stmt of stmts){results.push(await stmt.all())}sql.exec('COMMIT');return results}catch(e){sql.exec('ROLLBACK');throw e}}};
 return {sql,env:{DB:db,OFFICE_AUTH_ENV:'preview',OFFICE_GOOGLE_ALLOWED_EMAILS:a+','+b,OFFICE_HMAC_KEY_V1:'12'.repeat(32),OFFICE_AI_VAULT_KEY_V1:'34'.repeat(32)}};
}
test('Google contract preserves ownership, rejects legacy issuance and old Agent creation',async()=>{
 const {env,sql}=setup(),call=(action,data={})=>dispatch({action,...data},env.DB,env,{});
 const u=(await call('google_login',{email:a,sub:'fixture-a',token_hash:ta})).user;
 const v=(await call('google_login',{email:b,sub:'fixture-b',token_hash:tb})).user;
 assert.notEqual(u.id,v.id);
 assert.equal((await call('status',{token_hash:ta})).user.id,u.id);
 await assert.rejects(call('google_login',{email:a,sub:'different',token_hash:'c'.repeat(64)}),{status:403});
 await assert.rejects(call('issue',{user_id:u.id,token_hash:'c'.repeat(64)}),{status:403});
 await assert.rejects(call('agent_create',{token_hash:ta}),{status:403});
 assert.deepEqual((await call('agent_list',{token_hash:ta})).tasks,[]);
 const project=(await call('create',{token_hash:ta,project:{topic:'fixture',status:'draft'}})).project;
 await assert.rejects(call('get',{token_hash:tb,id:project.id}),{status:404});
 const id='aaaaaaaa-1111-1111-1111-111111111111',r={token_hash:ta,request_id:id,fingerprint:'c'.repeat(64),lease:'d'.repeat(64),role:'atlas',prompt:'fixture'};
 assert.equal((await call('ai_task_reserve',r)).granted,true);
 await call('ai_task_finish',{...r,status:'completed',draft:'fixture result',provider:'Groq',model:'fixture'});
 assert.equal((await call('ai_task_get',{token_hash:tb,request_id:id})).task,null);
 const {task}=await call('ai_task_get',{token_hash:ta,request_id:id});
 assert.equal(task.draft,'fixture result');
 assert.equal((await call('ai_task_decide',{token_hash:ta,request_id:id,review_sha256:task.review_sha256,decision:'approved'})).decision,'approved');
 assert.equal((await call('ai_task_overview',{token_hash:ta})).totals.approved,1);
 assert.equal((await call('ai_task_overview',{token_hash:tb})).totals.total,0);
 sql.exec(readFileSync(new URL('migration-github-owner-login.sql',import.meta.url),'utf8'));
 await call('logout',{token_hash:ta});await assert.rejects(call('status',{token_hash:ta}),{status:401});
 assert.equal(sql.prepare('PRAGMA foreign_key_check').all().length,0);
});
test('HMAC HTTP accepts exact environment and rejects replay, tampering and expired nonce',async()=>{
 const {env}=setup(),enc=new TextEncoder(),hex=v=>Buffer.from(v).toString('hex'),now=Math.floor(Date.now()/1000);
 const key=await crypto.subtle.importKey('raw',Buffer.from(env.OFFICE_HMAC_KEY_V1,'hex'),{name:'HMAC',hash:'SHA-256'},false,['sign']);
 async function send(nonce,body='{"action":"health"}',context='preview',stamp=now,actual=body){
  const hash=hex(await crypto.subtle.digest('SHA-256',enc.encode(body)));
  const signature=hex(await crypto.subtle.sign('HMAC',key,enc.encode(['ai-writing-office:'+context+':v1','POST','/internal',String(stamp),nonce,hash].join('\n'))));
  return worker.fetch(new Request('https://fixture.invalid/internal',{method:'POST',headers:{'Content-Type':'application/json','X-Office-Auth':'hmac-v1','X-Office-Timestamp':String(stamp),'X-Office-Nonce':nonce,'X-Office-Signature':signature},body:actual}),env,{});
 }
 assert.equal((await send('1'.repeat(32))).status,200);
 assert.equal((await send('1'.repeat(32))).status,403);
 assert.equal((await send('2'.repeat(32),'{"action":"health"}','production')).status,403);
 assert.equal((await send('3'.repeat(32),'{"action":"health"}','preview',now-61)).status,403);
 assert.equal((await send('4'.repeat(32),'{"action":"health"}','preview',now,'{"action":"status"}')).status,403);
 assert.equal((await send('5'.repeat(32),'{')).status,400);
});

test('encrypted role vault has isolated owner, independent keys, CAS and safe metadata',async()=>{
 const {env,sql}=setup(),call=(action,data={})=>dispatch({action,...data},env.DB,env,{});
 await call('google_login',{email:a,sub:'fixture-a',token_hash:ta});
 await call('google_login',{email:b,sub:'fixture-b',token_hash:tb});
 const args={token_hash:ta,role:'atlas',revision:0,auto:false,free_confirmed:true,primary:{provider:'Groq',model:'fixture',api_key:'fixture-key-atlas'},fallback:null};
 const first=await call('ai_vault_save',args);
 assert.equal(first.saved.primary.has_key,true);
 assert.ok(!JSON.stringify(first).includes('fixture-key-atlas'));
 await call('ai_vault_save',{...args,role:'mia',primary:{...args.primary,api_key:'fixture-key-mia'}});
 assert.equal((await call('ai_vault_credentials',{token_hash:ta,role:'mia'})).primary.api_key,'fixture-key-mia');
 assert.equal((await call('ai_vault_credentials',{token_hash:ta,role:'atlas'})).primary.api_key,'fixture-key-atlas');
 assert.deepEqual((await call('ai_vault_list',{token_hash:tb})).roles,[]);
 assert.ok(!JSON.stringify((await call('ai_vault_list',{token_hash:ta}))).includes('fixture-key'));
 assert.ok(!JSON.stringify(sql.prepare('SELECT * FROM ai_role_vault').all()).includes('fixture-key'));
 await assert.rejects(call('ai_vault_save',args),{status:409});
 await assert.rejects(call('ai_vault_save',{...args,revision:1,primary:{provider:'OpenRouter Free',model:'paid/model',api_key:'fixture-key-paid'}}),{status:400});
 await call('ai_vault_save',{...args,revision:1,primary:{...args.primary,api_key:''}});
 assert.equal((await call('ai_vault_credentials',{token_hash:ta,role:'atlas'})).primary.api_key,'fixture-key-atlas');
 await call('ai_vault_save',{...args,revision:2,primary:null});
 assert.equal((await call('ai_vault_credentials',{token_hash:ta,role:'atlas'})).primary,null);
 sql.prepare("UPDATE ai_role_vault SET ciphertext=(CASE substr(ciphertext,1,1) WHEN '0' THEN '1' ELSE '0' END)||substr(ciphertext,2) WHERE role='mia'").run();
 await assert.rejects(call('ai_vault_credentials',{token_hash:ta,role:'mia'}),{status:503});
});

test('workflow creation and ordered reservations are durable, owner-bound and not replayed',async()=>{
 const {env}=setup();env.OFFICE_AI_WORKFLOW_ENABLED='1';
 const call=(action,data={})=>dispatch({action,...data},env.DB,env,{});
 await call('google_login',{email:a,sub:'fixture-a',token_hash:ta});await call('google_login',{email:b,sub:'fixture-b',token_hash:tb});
 const wid='cccccccc-1111-1111-1111-111111111111',id1='aaaaaaaa-1111-1111-1111-111111111111',id2='bbbbbbbb-1111-1111-1111-111111111111';
 const stage=(role,request_id)=>({role,request_id,revision:1,primary:{provider:'Groq',model:'fixture',connection:'vault-'+role+'-primary'},fallback:null,auto:false});
 const plan=[stage('atlas',id1),stage('mia',id2)],args={token_hash:ta,workflow_id:wid,goal:'synthetic goal',plan};
 const initial=await call('ai_workflow_create',args);assert.equal(initial.workflow.stages[0].status,'pending');
 assert.deepEqual(await call('ai_workflow_create',args),initial);
 await assert.rejects(call('ai_workflow_create',{...args,goal:'changed'}),{status:409});
 assert.deepEqual((await call('ai_workflow_list',{token_hash:tb})).workflows,[]);
 await assert.rejects(call('ai_workflow_get',{token_hash:tb,workflow_id:wid}),{status:404});
 const r=(s)=>({token_hash:ta,workflow_id:wid,request_id:s.request_id,role:s.role,prompt:'fixture',fingerprint:'a'.repeat(64),lease:'b'.repeat(64)});
 await assert.rejects(call('ai_task_reserve',{...r(plan[0]),workflow_id:undefined}),{status:409});
 await assert.rejects(call('ai_task_reserve',r(plan[1])),{status:409});
 assert.equal((await call('ai_task_reserve',r(plan[0]))).granted,true);
 assert.equal((await call('ai_task_reserve',{...r(plan[0]),lease:'c'.repeat(64)})).granted,false);
 await call('ai_task_finish',{...r(plan[0]),status:'completed',draft:'first draft',provider:'Groq',model:'fixture'});
 const saved=(await call('ai_workflow_get',{token_hash:ta,workflow_id:wid})).workflow;
 assert.equal(saved.stages[0].status,'completed');assert.equal(saved.stages[0].has_draft,true);assert.equal(saved.stages[1].status,'pending');
 const task=(await call('ai_task_get',{token_hash:ta,request_id:id1})).task;
 await call('ai_task_decide',{token_hash:ta,request_id:id1,review_sha256:task.review_sha256,decision:'rejected'});
 await assert.rejects(call('ai_task_reserve',r(plan[1])),{status:409});
 assert.equal((await call('ai_quota_status',{token_hash:ta})).own,2);
});
test('workflow stage can advance only after completed predecessor and cannot steal pre-existing request',async()=>{
 const {env}=setup();env.OFFICE_AI_WORKFLOW_ENABLED='1';
 const call=(action,data={})=>dispatch({action,...data},env.DB,env,{});
 await call('google_login',{email:a,sub:'fixture-a',token_hash:ta});
 const wid='cccccccc-1111-1111-1111-111111111112',ids=['aaaaaaaa-1111-1111-1111-111111111112','bbbbbbbb-1111-1111-1111-111111111112'];
 const plan=['atlas','eva'].map((role,i)=>({role,request_id:ids[i],revision:1,primary:{provider:'Groq',model:'fixture',connection:'vault-'+role+'-primary'},fallback:null,auto:false}));
 const args={token_hash:ta,workflow_id:wid,goal:'fixture',plan};
 const r=i=>({token_hash:ta,request_id:ids[i],role:plan[i].role,prompt:'fixture',fingerprint:'a'.repeat(64),lease:'b'.repeat(64)});
 await call('ai_workflow_create',args);
 await call('ai_task_reserve',{...r(0),workflow_id:wid});
 await call('ai_task_finish',{...r(0),status:'completed',draft:'fixture',provider:'Groq',model:'fixture'});
 assert.equal((await call('ai_task_reserve',{...r(1),workflow_id:wid})).granted,true);
 await call('ai_task_finish',{...r(1),status:'review',draft:'partial',provider:'Groq',model:'fixture'});
 assert.equal((await call('ai_workflow_get',{token_hash:ta,workflow_id:wid})).workflow.stages[1].status,'review');
 await assert.rejects(call('ai_workflow_create',{...args,workflow_id:'cccccccc-1111-1111-1111-111111111113'}),{status:409});
});

test('extended providers are disabled by default and vault policy is explicit and owner scoped',async()=>{
 const {env,sql}=setup(),call=(action,data={})=>dispatch({action,...data},env.DB,env,{});
 await call('google_login',{email:a,sub:'fixture-a',token_hash:ta});
 await call('google_login',{email:b,sub:'fixture-b',token_hash:tb});
 const args={token_hash:ta,role:'atlas',revision:0,auto:false,free_confirmed:true,primary:{provider:'Z.ai',model:'glm-4.7-flash',api_key:'synthetic-key-zai'},fallback:null};
 assert.equal((await call('ai_vault_list',{token_hash:ta})).providers.length,3);
 await assert.rejects(call('ai_vault_save',args),{status:409});
 env.OFFICE_AI_EXTENDED_FREE_PROVIDERS='Z.ai,Cloudflare Workers AI,SambaNova,Cohere,Mistral AI,NVIDIA NIM';
 assert.equal((await call('ai_vault_list',{token_hash:ta})).providers.length,6);
 await assert.rejects(call('ai_vault_save',{...args,primary:{...args.primary,model:'glm-paid-model'}}),{status:400});
 await assert.rejects(call('ai_vault_save',{...args,primary:{provider:'Cloudflare Workers AI',model:'https://evil.example',api_key:'synthetic-key'}}),{status:400});
 const saved=await call('ai_vault_save',args);assert.equal(saved.saved.primary.provider,'Z.ai');assert.ok(!JSON.stringify(saved).includes('synthetic-key'));
 assert.equal((await call('ai_vault_credentials',{token_hash:ta,role:'atlas'})).primary.api_key,'synthetic-key-zai');
 assert.ok(!JSON.stringify(sql.prepare('SELECT * FROM ai_role_vault').all()).includes('synthetic-key'));
 assert.deepEqual((await call('ai_vault_list',{token_hash:tb})).roles,[]);
 env.OFFICE_AI_TEST_QUOTA_ENABLED='1';env.OFFICE_AI_EVAL_TEST_PROVIDERS='Cohere,NVIDIA NIM';
 const capability=await call('ai_vault_list',{token_hash:ta});assert.equal(capability.providers.length,6);assert.equal(capability.testProviders.length,8);
 await call('ai_vault_save',{...args,role:'leo',primary:{provider:'NVIDIA NIM',model:'fixture/model',api_key:'synthetic-key-nim'}});
 assert.ok(!JSON.stringify(await call('ai_vault_list',{token_hash:ta})).includes('synthetic-key-nim'));
 env.OFFICE_AI_EVALUATION_MODE='1';
 assert.equal((await call('ai_vault_list',{token_hash:ta})).providers.length,9);
 delete env.OFFICE_AI_EXTENDED_FREE_PROVIDERS;
 assert.equal((await call('ai_vault_credentials',{token_hash:ta,role:'atlas'})).providers.length,3);
});

test('same-provider model switches reuse only the original role and slot credential',async()=>{
 const {env,sql}=setup();
 env.OFFICE_AI_EXTENDED_FREE_PROVIDERS='Cloudflare Workers AI,Z.ai,Cohere,SambaNova,Mistral AI,NVIDIA NIM';env.OFFICE_AI_EVALUATION_MODE='1';env.OFFICE_AUTH_ENV='preview';
 const call=(action,data={})=>dispatch({action,...data},env.DB,env,{});
 await call('google_login',{email:a,sub:'fixture-a',token_hash:ta});await call('google_login',{email:b,sub:'fixture-b',token_hash:tb});
 const account='a'.repeat(32),other='b'.repeat(32),cf=m=>account+'/@cf/openai/gpt-oss-'+m,base={token_hash:ta,role:'atlas',revision:0,auto:false,free_confirmed:true,fallback:null};
 const cases=[
 ['Groq','openai/gpt-oss-20b','openai/gpt-oss-120b'],['Google Gemini','gemini-test-a','gemini-test-b'],
 ['OpenRouter Free','fixture/first:free','fixture/second:free'],['Cloudflare Workers AI',cf('20b'),cf('120b')],
 ['Z.ai','glm-4.5-flash','glm-4.7-flash'],['Cohere','command-test-a','command-test-b'],['SambaNova','fixture-a','fixture-b'],['Mistral AI','fixture-a','fixture-b'],['NVIDIA NIM','fixture/model-a','fixture/model-b']];
 let revision=0;
 for(const [provider,first,second] of cases){
  const key='fixture-secret-'+revision,primary={provider,model:first,api_key:key};
  const old=await call('ai_vault_save',{...base,revision,primary});revision++;
  const changed=await call('ai_vault_save',{...base,revision,primary:{provider,model:second,api_key:''}});revision++;
  assert.equal(changed.saved.revision,revision);assert.equal(changed.saved.primary.model,second);assert.equal(changed.saved.primary.has_key,true);
  assert.equal((await call('ai_vault_credentials',{token_hash:ta,role:'atlas'})).primary.api_key,key);
  assert.ok(changed.saved.primary.approved_until>=old.saved.primary.approved_until);
  assert.ok(!JSON.stringify(changed).includes(key));
  await assert.rejects(call('ai_vault_save',{...base,revision:revision-1,primary:{provider,model:first,api_key:''}}),{status:409});
 }
 await assert.rejects(call('ai_vault_save',{...base,revision,primary:{provider:'Groq',model:'fixture',api_key:''}}),{status:400});
 await assert.rejects(call('ai_vault_save',{...base,revision:0,role:'mia',primary:{provider:'NVIDIA NIM',model:'fixture/model-b',api_key:''}}),{status:400});
 await assert.rejects(call('ai_vault_save',{...base,revision:0,token_hash:tb,primary:{provider:'NVIDIA NIM',model:'fixture/model-b',api_key:''}}),{status:400});
 await assert.rejects(call('ai_vault_save',{...base,revision,free_confirmed:false,primary:{provider:'NVIDIA NIM',model:'fixture/model-a',api_key:''}}),{status:400});
 const primary={provider:'Cloudflare Workers AI',model:cf('20b'),api_key:'fixture-cf-primary'},fallback={provider:'Cloudflare Workers AI',model:cf('120b'),api_key:'fixture-cf-fallback'};
 await call('ai_vault_save',{...base,revision,primary,fallback,auto:true});revision++;
 await assert.rejects(call('ai_vault_save',{...base,revision,primary:{...primary,model:other+'/@cf/openai/gpt-oss-20b',api_key:''},fallback:{...fallback,api_key:''},auto:true}),{status:400});
 await call('ai_vault_save',{...base,revision,primary:{...primary,model:cf('120b'),api_key:''},fallback:{...fallback,model:cf('20b'),api_key:''},auto:true});revision++;
 const got=await call('ai_vault_credentials',{token_hash:ta,role:'atlas'});
 assert.equal(got.primary.api_key,primary.api_key);assert.equal(got.fallback.api_key,fallback.api_key);assert.equal(got.auto,true);
 await call('ai_vault_save',{...base,revision,primary:{...primary,model:other+'/@cf/openai/gpt-oss-20b',api_key:'fixture-new-account-key'},fallback:{...fallback,model:cf('20b'),api_key:''},auto:true});
 assert.equal((await call('ai_vault_credentials',{token_hash:ta,role:'atlas'})).primary.api_key,'fixture-new-account-key');
 assert.ok(!JSON.stringify(sql.prepare('SELECT * FROM ai_role_vault').all()).includes('fixture-cf'));
});

test('optional GitHub owner login inherits the same Cloud workspace and revokes by policy epoch',async()=>{
 const {env,sql}=setup(),call=(action,data={})=>dispatch({action,...data},env.DB,env,{});
 const googleOwner=(await call('google_login',{email:a,sub:'owner-google-fixture',token_hash:ta})).user;
 const other=(await call('google_login',{email:b,sub:'other-google-fixture',token_hash:tb})).user;
 const project=(await call('create',{token_hash:ta,project:{topic:'saved earlier',status:'draft'}})).project;
 Object.assign(env,{OFFICE_GITHUB_LOGIN_ENABLED:'1',OFFICE_GITHUB_LOGIN_USER_ID:'123456',
                   OFFICE_GITHUB_LOGIN_CLOUD_OWNER_ID:googleOwner.id,OFFICE_GITHUB_LOGIN_EPOCH:'a'.repeat(32)});
 const tg='c'.repeat(64);
 assert.equal((await call('github_login_ready')).ready,false,'Preview cannot enable this provider');
 await assert.rejects(call('github_login',{github_id:'123456',token_hash:tg}),{status:403});
 env.OFFICE_AUTH_ENV='production';
 assert.equal((await call('github_login_ready')).ready,false,'Missing migration cannot enable the login button');
 assert.equal((await call('status',{token_hash:ta})).user.id,googleOwner.id,'Existing Google unaffected before migration');
 sql.exec(readFileSync(new URL('migration-github-owner-login.sql',import.meta.url),'utf8'));
 assert.equal((await call('github_login_ready')).ready,true);
 await assert.rejects(call('github_login',{github_id:'123457',token_hash:tg}),{status:403});
 assert.equal((await call('github_login',{github_id:'123456',token_hash:tg})).user.id,googleOwner.id);
 assert.equal((await call('get',{token_hash:tg,id:project.id})).project.topic,'saved earlier');
 await assert.rejects(call('get',{token_hash:tb,id:project.id}),{status:404});
 env.OFFICE_GITHUB_LOGIN_CLOUD_OWNER_ID=other.id;
 await assert.rejects(call('status',{token_hash:tg}),{status:401});
 env.OFFICE_GITHUB_LOGIN_CLOUD_OWNER_ID=googleOwner.id;
 env.OFFICE_GITHUB_LOGIN_EPOCH='b'.repeat(32);
 await assert.rejects(call('status',{token_hash:tg}),{status:401});
 const tg2='d'.repeat(64);
 await call('github_login',{github_id:'123456',token_hash:tg2});
 await call('logout',{token_hash:tg2});
 await assert.rejects(call('status',{token_hash:tg2}),{status:401});
 assert.equal((await call('status',{token_hash:ta})).user.id,googleOwner.id);
 assert.equal(sql.prepare('SELECT COUNT(*) AS n FROM users').get().n,2);
});
