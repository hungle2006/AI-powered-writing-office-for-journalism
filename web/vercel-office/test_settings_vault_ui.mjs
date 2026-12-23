import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
const source=await readFile(new URL('./public/settings-studio.mjs',import.meta.url),'utf8');
const html=await readFile(new URL('./public/ai-settings.html',import.meta.url),'utf8');
const initialRows=[...html.matchAll(/<button type="button" class="person-button" disabled aria-pressed="(?:true|false)"><span class="person-initials">([^<]+)<\/span><span class="person-label"><strong>([^<]+)<\/strong><small>([^<]+)<\/small><\/span><span class="person-ready"><\/span><\/button>/g)];
assert.equal(initialRows.length,12,'fixture reads the initial buttons from the shipped page');
const tick=()=>new Promise(r=>setImmediate(r));
const ids=['settings-form','vault-status','vault-login','vault-retry','vault-card','vault-badge','vault-config','vault-details','vault-technical','auto','free','vault-confirm','vault-save','vault-remove','export','count','people','people-caption','search','fallback-details','test-result','simulate','person-name','person-role','person-avatar','save-status',...['primary','fallback'].flatMap(n=>['provider','model','connection','api-key','key-status'].map(f=>n+'-'+f))];
function fixture({enabled=true,initialStatus=200,providers,testProviders}={}){
 const el=(tag='')=>({tag,value:'',checked:false,disabled:false,dataset:{},textContent:'',events:{},children:[],contains(v){return this.children.includes(v)},addEventListener(k,f){this.events[k]=f},dispatchEvent(e){this.events[e.type]?.(e)},setAttribute(){},replaceChildren(...c){this.children=c.flatMap(v=>v?.tag==='fragment'?v.children:[v])},append(...c){this.children.push(...c)},add(c){this.children.push(c)},querySelectorAll(t){return this.children.filter(x=>x.tag===t)},querySelector(t){return this.children.find(x=>'.'+x.className===t)}});
 const n=Object.fromEntries(ids.map(id=>[id,Object.assign(el(),{id})])),calls=[];
 const personRow=([,initials,name,role])=>{
  const row=Object.assign(el('button'),{className:'person-button',disabled:true});
  const strong=Object.assign(el('strong'),{textContent:name}),small=Object.assign(el('small'),{textContent:role});
  row.append(Object.assign(el('span'),{className:'person-initials',textContent:initials}),
   Object.assign(el('span'),{className:'person-label',children:[strong,small]}),
   Object.assign(el('span'),{className:'person-ready'}));
  const byClass=row.querySelector.bind(row);
  row.querySelector=q=>q==='strong'?strong:q==='small'?small:byClass(q);
  row.cloneNode=()=>personRow([null,initials,name,role]);
  row.focus=()=>{doc.activeElement=row};
  return row;
 };
 n.people.append(...initialRows.map(personRow));
 const fetch=async(url,opts)=>{const d=JSON.parse(opts.body);calls.push(d);let j;if(d.action==='ai_account_vault_list'&&calls.length===1&&initialStatus!==200)return {ok:false,status:initialStatus,json:async()=>({error:'fixture'})};
  if(d.action==='ai_account_vault_list')j={enabled,owner_id:'fixture-owner',roles:[],providers,testProviders};
  else{const pub=(v,name)=>v?{provider:v.provider,model:v.model,connection:'vault-'+d.role+'-'+name,has_key:true,approved_until:Math.floor(Date.now()/1000)+2000}:null;j={saved:{role:d.role,revision:d.revision+1,auto:d.auto,primary:pub(d.primary,'primary'),fallback:pub(d.fallback,'fallback')}}}
  return {ok:true,json:async()=>j};
 };
 const documentListeners=new Map(),scrolls=[];
 const doc={
  getElementById:id=>n[id],querySelectorAll:q=>q==='#people > .person-button'?n.people.children:[],createDocumentFragment:()=>el('fragment'),createElement:el,createTextNode:s=>s,
  addEventListener(type,listener,options){documentListeners.set(type,{listener,options});},
  scrollingElement:{clientHeight:600,scrollHeight:1200,scrollBy(options){scrolls.push(options);}},
 };
 new Function('document','window','fetch','Option','Event','confirm',source)(doc,{addEventListener(){}},fetch,function(t,v){this.value=v;this.text=t},class{constructor(type){this.type=type}},()=>true);
 return {n,calls,doc,documentListeners,scrolls};
}
test('settings wheel routes vertical roster and heading scroll without intercepting other gestures',async()=>{
 const {doc,documentListeners,scrolls,calls}=fixture();await tick();
 const wheel=documentListeners.get('wheel');
 assert.deepEqual(wheel.options,{capture:true,passive:false});
 const target=(...selectors)=>({closest:selector=>selectors.includes(selector)?{}:null});
 const roster=target('.settings-people,.person-heading');
 const dispatch=overrides=>{
  const event={target:roster,deltaY:10,deltaX:0,deltaMode:0,cancelable:true,defaultPrevented:false,
   preventDefault(){this.defaultPrevented=true;},...overrides};
  wheel.listener(event);return event.defaultPrevented;
 };
 assert.equal(dispatch({}),true);
 assert.equal(dispatch({deltaY:-2,deltaMode:1}),true);
 assert.equal(dispatch({deltaY:1,deltaMode:2}),true);
 for(const overrides of [{ctrlKey:true},{shiftKey:true},{deltaX:20},{cancelable:false},{deltaY:0},
  {target:target()},{target:target('.settings-people,.person-heading','select,textarea')}])
  assert.equal(dispatch(overrides),false);
 assert.equal(dispatch({defaultPrevented:true}),true);
 doc.scrollingElement.scrollHeight=doc.scrollingElement.clientHeight;
 assert.equal(dispatch({}),false);
 assert.deepEqual(scrolls,[{top:10,behavior:'instant'},{top:-32,behavior:'instant'},{top:600,behavior:'instant'}]);
 assert.equal(calls.length,1);
});

test('password inputs are masked; no browser storage of any keys',()=>{
 for(const name of ['primary','fallback'])assert.ok(html.includes('id="'+name+'-api-key" type="password"'));
 assert.ok(!/localStorage|sessionStorage/.test(source));
});
test('save requires explicit confirmation, writes a single role, then clears password and shows only metadata',async()=>{
 const {n,calls}=fixture();await tick();
 n['primary-provider'].value='Groq';n['primary-model'].value='fixture';n['primary-api-key'].value='synthetic-not-a-real-key';
 n['settings-form'].events.input({target:n['primary-api-key']});
 n['settings-form'].events.submit({preventDefault(){}});await tick();assert.equal(calls.length,1);
 n['vault-confirm'].checked=true;n['settings-form'].events.input({target:n['vault-confirm']});
 n['settings-form'].events.submit({preventDefault(){}});await tick();
 assert.equal(calls[1].fallback,null);assert.equal(calls[1].auto,false);assert.equal(n.auto.disabled,true);
 assert.equal(calls[1].role,'atlas');assert.equal(calls[1].expected_owner,'fixture-owner');assert.equal(calls[1].primary.api_key,'synthetic-not-a-real-key');
 assert.equal(n['primary-api-key'].value,'');assert.match(n['primary-key-status'].textContent,/Đã lưu khóa/);
 n.people.children[4].onclick();assert.equal(n['person-name'].textContent,'Mia');assert.equal(n['primary-api-key'].value,'');assert.equal(n['primary-provider'].value,'');
 n.people.children[0].onclick();assert.equal(n['primary-provider'].value,'Groq');assert.equal(n['primary-api-key'].value,'');
 n['vault-remove'].onclick();await tick();assert.equal(calls[2].primary,null);assert.equal(calls[2].fallback,null);assert.equal(calls[2].revision,1);
});
test('vault disabled never sends keys or permits writes',async()=>{
 const {n,calls}=fixture({enabled:false});await tick();
 assert.equal(n['primary-api-key'].disabled,true);assert.equal(n['vault-save'].disabled,true);
 n['settings-form'].events.submit({preventDefault(){}});await tick();assert.equal(calls.length,1);
});

test('fallback is optional; adding and removing it switches automatic fallback off without removing primary',async()=>{
 const {n,calls}=fixture();await tick();
 n['primary-provider'].value='Groq';n['primary-model'].value='fixture';n['primary-api-key'].value='fixture-primary-key';
 n['fallback-provider'].value='OpenRouter Free';
 n['settings-form'].events.input({target:n['fallback-provider']});assert.equal(n.auto.disabled,false);n.auto.checked=true;
 n['fallback-model'].value='fixture/free:free';n['fallback-api-key'].value='fixture-fallback-key';
 n['vault-confirm'].checked=true;n['settings-form'].events.submit({preventDefault(){}});await tick();
 assert.equal(calls[1].auto,true);assert.equal(calls[1].fallback.api_key,'fixture-fallback-key');
 n['fallback-provider'].value='';n['settings-form'].events.input({target:n['fallback-provider']});assert.equal(n.auto.disabled,true);assert.equal(n.auto.checked,false);
 n['vault-confirm'].checked=true;n['settings-form'].events.submit({preventDefault(){}});await tick();
 assert.equal(calls[2].fallback,null);assert.equal(calls[2].auto,false);assert.equal(calls[2].primary.provider,'Groq');assert.equal(calls[2].primary.api_key,'');
});

test('locked unauthenticated vault exposes canonical login and retry restores access',async()=>{
 const {n,calls}=fixture({initialStatus:401});await tick();
 assert.match(n['vault-technical'].textContent,/HTTP 401/);assert.equal(n['vault-config'].hidden,true);assert.equal(n['vault-login'].hidden,false);
 assert.equal(n['primary-provider'].disabled,true);assert.equal(n['vault-retry'].disabled,false);
 n['vault-retry'].onclick();await tick();
 assert.equal(calls.length,2);assert.equal(n['primary-provider'].disabled,false);assert.equal(n['vault-login'].hidden,true);
 assert.equal(n['primary-model'].disabled,true);
 n['primary-provider'].value='Groq';n['settings-form'].events.input({target:n['primary-provider']});
 assert.equal(n['primary-model'].disabled,false);
});
test('disabled and upstream failure display distinct diagnostics',async()=>{
 const a=fixture({enabled:false}),b=fixture({initialStatus:503});await tick();
 assert.match(a.n['vault-technical'].textContent,/VAULT_DISABLED/);assert.equal(a.n['vault-login'].hidden,true);assert.equal(a.n['vault-config'].hidden,false);
 assert.match(b.n['vault-technical'].textContent,/HTTP 503/);assert.equal(b.n['vault-config'].hidden,true);assert.equal(b.n['vault-login'].hidden,true);
 assert.equal(b.n['primary-provider'].disabled,true);
 assert.ok(html.includes('href="https://ai-writing-office.vercel.app/api/cloud?google=start"'));
});

test('all nine providers visible, new choices locked until server capability agreement',async()=>{
 const {n,calls}=fixture();await tick();
 const options=n['primary-provider'].children;
 assert.equal(options.length,10);assert.equal(options.filter(o=>o.disabled).length,6);
 assert.ok(options.find(o=>o.value==='Z.ai').disabled);
 n['primary-provider'].value='Z.ai';n['primary-model'].value='glm-4.7-flash';n['primary-api-key'].value='fixture-key';
 n['vault-confirm'].checked=true;n['settings-form'].events.submit({preventDefault(){}});await tick();
 assert.equal(calls.length,1);
 const active=fixture({providers:['Groq','Google Gemini','OpenRouter Free','Z.ai']});await tick();
 assert.equal(active.n['primary-provider'].children.find(o=>o.value==='Z.ai').disabled,false);
 active.n['primary-provider'].value='Z.ai';active.n['settings-form'].events.input({target:active.n['primary-provider']});
 assert.equal(active.n['primary-model'].placeholder,'glm-4.7-flash');
 active.n['primary-model'].value='glm-4.7-flash';active.n['primary-api-key'].value='fixture-key';active.n['vault-confirm'].checked=true;active.n['settings-form'].events.submit({preventDefault(){}});await tick();
 assert.equal(active.calls[1].primary.provider,'Z.ai');
 assert.equal(active.n['primary-api-key'].value,'');
});

test('evaluation provider option is labelled test-only while unsupported Mistral is locked',async()=>{const {n,calls}=fixture({providers:['Groq','Z.ai'],testProviders:['Groq','Z.ai','NVIDIA NIM']});await tick();const opts=n['primary-provider'].children;assert.match(opts.find(o=>o.value==='NVIDIA NIM').text,/chỉ kiểm tra mẫu/);assert.equal(opts.find(o=>o.value==='NVIDIA NIM').disabled,false);assert.equal(opts.find(o=>o.value==='Mistral AI').disabled,true);n['primary-provider'].value='NVIDIA NIM';n['primary-model'].value='fixture/model';n['primary-api-key'].value='synthetic-nim-key';n['vault-confirm'].checked=true;n['settings-form'].events.submit({preventDefault(){}});await tick();assert.equal(calls[1].primary.provider,'NVIDIA NIM');assert.equal(n['primary-api-key'].value,'')});

test('changing a saved model keeps password empty, labels reuse, and saves the new model',async()=>{
 const {n,calls}=fixture();await tick();
 n['primary-provider'].value='OpenRouter Free';n['primary-model'].value='fixture/first:free';n['primary-api-key'].value='synthetic-key-first';n['vault-confirm'].checked=true;n['settings-form'].events.submit({preventDefault(){}});await tick();
 assert.equal(n['primary-api-key'].value,'');assert.match(n['primary-api-key'].placeholder,/giữ API Key/);
 n['primary-model'].value='fixture/second:free';n['settings-form'].events.input({target:n['primary-model']});
 assert.match(n['primary-key-status'].textContent,/Dùng lại khóa cho model mới/);assert.equal(n['vault-save'].disabled,true);assert.equal(n['primary-api-key'].value,'');
 n['vault-confirm'].checked=true;n['settings-form'].events.input({target:n['vault-confirm']});n['settings-form'].events.submit({preventDefault(){}});await tick();
 assert.equal(calls[2].revision,1);assert.deepEqual(calls[2].primary,{provider:'OpenRouter Free',model:'fixture/second:free',api_key:''});
 assert.equal(n['primary-model'].value,'fixture/second:free');assert.equal(n['primary-api-key'].value,'');
 n['primary-provider'].value='Groq';n['settings-form'].events.input({target:n['primary-provider']});assert.match(n['primary-key-status'].textContent,/Không dùng lại khóa/);assert.equal(n['primary-api-key'].placeholder,'Nhập khóa API mới');
});
test('Cloudflare key reuse hint is restricted to same account and slot',async()=>{
 const {n,calls}=fixture({providers:['Groq','Cloudflare Workers AI']});await tick();
 const account='a'.repeat(32),other='b'.repeat(32),model=account+'/@cf/openai/gpt-oss-20b';
 n['primary-provider'].value='Cloudflare Workers AI';n['primary-model'].value=model;n['primary-api-key'].value='synthetic-cf-key';n['vault-confirm'].checked=true;n['settings-form'].events.submit({preventDefault(){}});await tick();
 n['primary-model'].value=account+'/@cf/openai/gpt-oss-120b';n['settings-form'].events.input({target:n['primary-model']});assert.match(n['primary-key-status'].textContent,/Dùng lại khóa/);
 n['primary-model'].value=other+'/@cf/openai/gpt-oss-20b';n['settings-form'].events.input({target:n['primary-model']});assert.equal(n['primary-api-key'].placeholder,'Nhập khóa API mới');assert.match(n['primary-key-status'].textContent,/Không dùng lại khóa/);
 n['fallback-provider'].value='Cloudflare Workers AI';n['fallback-model'].value=model;n['settings-form'].events.input({target:n['fallback-model']});assert.equal(n['fallback-api-key'].placeholder,'Nhập khóa API mới');
 assert.equal(calls.length,2);
});


test('roster searches names and Vietnamese roles without accents and explains no matches',async()=>{
 const {n,calls}=fixture();await tick();
 n.search.value='nghien cuu';n.search.events.input();
 assert.equal(n.people.children.length,1);assert.equal(n.people.children[0].dataset.index,'1');
 assert.equal(n['people-caption'].textContent,'1 / 12 nhân sự');
 n.search.value='khong co';n.search.events.input();assert.match(n.people.children[0].textContent,/Không tìm thấy/);
 assert.equal(n['people-caption'].textContent,'0 / 12 nhân sự');assert.equal(calls.length,1);
});
test('unavailable vault is not zero saved slots; backup expansion follows saved slot',async()=>{
 const a=fixture({initialStatus:401});await tick();
 assert.equal(a.n.count.children[0],'—');assert.equal(a.n['fallback-details'].open,false);
 assert.match(a.n['save-status'].textContent,/Đăng nhập Google/);
 const b=fixture();await tick();
 assert.equal(b.n.count.children[0],'0');assert.equal(b.n['fallback-details'].open,false);
 b.n['primary-provider'].value='Groq';b.n['primary-model'].value='test';b.n['primary-api-key'].value='test-primary';
 b.n['fallback-provider'].value='OpenRouter Free';b.n['fallback-model'].value='test/free:free';b.n['fallback-api-key'].value='test-fallback';
 b.n['vault-confirm'].checked=true;b.n['settings-form'].events.submit({preventDefault(){}});await tick();
 assert.equal(b.n['fallback-details'].open,true);assert.equal(b.n.count.children[0],'2');
});

test('roster activation preserves keyboard focus without stealing search focus',async()=>{
 const {n,doc}=fixture();await tick();
 const original=n.people.children[1];doc.activeElement=original;original.onclick();
 assert.notEqual(n.people.children[1],original);assert.equal(doc.activeElement,n.people.children[1]);
 doc.activeElement=n.search;n.search.events.input?.({target:n.search});
 assert.equal(doc.activeElement,n.search);
});
