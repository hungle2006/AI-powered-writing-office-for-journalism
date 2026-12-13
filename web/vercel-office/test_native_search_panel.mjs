import test from 'node:test';
import assert from 'node:assert/strict';
import {createNativeSearchPanel} from './public/native-search-panel.mjs';

const owner = '11111111-1111-1111-1111-111111111111';
function fixture(api) {
  const nodes = new Map();
  const get = name => nodes.get(name) ?? nodes.set(name,{value:'',disabled:false,checked:false}).get(name);
  const panel = createNativeSearchPanel(get, api, () => false);
  const n = id => get('native-search-'+id);
  return {panel,n};
}

test('status is explicit and does not send a query when Search Server is disabled', async () => {
  const calls=[];
  const {panel,n}=fixture(async (...args)=>{calls.push(args);return {enabled:false}});
  panel.setUser({id:owner});
  assert.equal(calls.length,0);
  await n('check').onclick();
  assert.deepEqual(calls,[['search_status']]);
  assert.match(n('status').textContent,/chưa được bật/);
  assert.equal(n('form').hidden,true);
  await n('run').onclick();
  assert.equal(calls.length,1);
});

test('editing revokes approval and a search consumes consent without sending project data', async () => {
  const calls=[];
  const {panel,n}=fixture(async (name,payload)=>{
    calls.push({name,payload});
    if(name==='search_status')return {enabled:true,pages:1};
    return {enabled:true,packet:{schema:'office.web-evidence.v1',query:payload.query,sources:[]}};
  });
  panel.setUser({id:owner,draft:'never send'});
  await n('check').onclick();
  assert.equal(n('form').hidden,false);
  n('query').value='reviewed terms';n('query').oninput();
  n('consent').checked=true;n('consent').onchange();
  assert.equal(n('run').disabled,false);
  n('query').value='adjusted terms';n('query').oninput();
  assert.equal(n('run').disabled,true);
  await n('run').onclick();
  assert.equal(calls.length,1);
  n('consent').checked=true;n('consent').onchange();
  await n('run').onclick();
  assert.deepEqual(calls[1],{name:'search_research',payload:{expected_owner:owner,consent:true,query:'adjusted terms',limit:3}});
  assert.equal(n('consent').checked,false);
  assert.equal(n('run').disabled,true);
  assert.match(n('status').textContent,/Không tự tìm nguồn khác/);
});

test('logout during an in-flight query clears output and fails closed', async () => {
  let finish;
  const {panel,n}=fixture(async name=>name==='search_status'?{enabled:true,pages:2}:new Promise(resolve=>{finish=resolve}));
  panel.setUser({id:owner});
  await n('check').onclick();
  n('query').value='reviewed terms';n('query').oninput();
  n('consent').checked=true;n('consent').onchange();
  const doing=n('run').onclick();
  panel.setUser(null);
  finish({enabled:true,packet:{schema:'office.web-evidence.v1',query:'reviewed terms',sources:[{excerpt:'not to be displayed'}]}});
  await doing;
  assert.equal(n('result').textContent,'');
  assert.equal(n('check').disabled,true);
  assert.equal(n('run').disabled,true);
});

test('a status response from a prior session cannot reopen search after signing back in', async () => {
  let finish;
  const {panel,n}=fixture(()=>new Promise(resolve=>{finish=resolve}));
  panel.setUser({id:owner});
  const doing=n('check').onclick();
  panel.setUser(null);
  panel.setUser({id:owner});
  finish({enabled:true,pages:1});
  await doing;
  assert.equal(n('form').hidden,true);
  assert.equal(n('check').disabled,false);
  assert.match(n('status').textContent,/Chưa kiểm tra/);
});

test('a prior session result cannot render or release newer session controls', async () => {
  let finish, finishCheck, checks=0;
  const {panel,n}=fixture(name=>{
    if (name==='search_status') {
      if (++checks===1) return Promise.resolve({enabled:true,pages:1});
      return new Promise(resolve=>{finishCheck=resolve});
    }
    return new Promise(resolve=>{finish=resolve});
  });
  panel.setUser({id:owner});
  await n('check').onclick();
  n('query').value='reviewed terms';n('query').oninput();
  n('consent').checked=true;n('consent').onchange();
  const doing=n('run').onclick();
  panel.setUser(null);
  panel.setUser({id:owner});
  const fresh=n('check').onclick();
  finish({enabled:true,packet:{schema:'office.web-evidence.v1',query:'reviewed terms',sources:[{excerpt:'stale result'}]}});
  await doing;
  assert.equal(n('result').textContent,'');
  assert.equal(n('check').disabled,true);
  assert.match(n('status').textContent,/Đang kiểm tra/);
  finishCheck({enabled:true,pages:1});
  await fresh;
  assert.equal(n('form').hidden,false);
  assert.equal(n('check').disabled,false);
});

test('zero corpus sends only reviewed query and displayed provider list; metadata is not evidence',async()=>{
 const calls=[];
 const {panel,n}=fixture(async(name,payload)=>{
  calls.push({name,payload});
  if(name==='search_live_status')return {enabled:true,storage:'none',providers:['crossref','wikipedia']};
  return {schema:'office.live-discovery.v1',query:payload.query,storage:'none',providers:[{provider:'crossref',status:'ok'}],results:[{title:'Candidate',url:'https://doi.org/10.1234/test',providers:['crossref']}]};
 });
 panel.setUser({id:owner});n('mode').value='live';n('mode').onchange();await n('check').onclick();
 n('query').value='public topic';n('query').oninput();n('consent').checked=true;n('consent').onchange();
 await n('run').onclick();
 assert.deepEqual(calls[1],{name:'search_live',payload:{expected_owner:owner,consent:true,query:'public topic',limit:3,providers:['crossref','wikipedia']}});
 assert.match(n('result').textContent,/Candidate/);assert.match(n('status').textContent,/chưa đọc toàn văn/);
 assert.equal(n('run').disabled,true);
});

test('private runner submits exact approved query once, polls without repeating it',async()=>{
 const calls=[];
 const {panel,n}=fixture(async(name,payload)=>{
  calls.push({name,payload});
  if(name==='search_runner_status')return {enabled:true,mode:'private_owned_runner',destination:'owner/private'};
  if(name==='search_runner_start')return {status:'queued',ticket:'signed',run_id:42};
  return {status:'completed',run_id:42,results:[{title:'Candidate',url:'https://example.org/'}]};
 });
 panel.setUser({id:owner});n('mode').value='runner';n('mode').onchange();await n('check').onclick();
 n('query').value='public query';n('query').oninput();n('consent').checked=true;n('consent').onchange();await n('run').onclick();
 assert.equal(n('run').disabled,true);assert.equal(n('runner-poll').hidden,false);
 await n('runner-poll').onclick();
 assert.deepEqual(calls.map(x=>x.name),['search_runner_status','search_runner_start','search_runner_result']);
 assert.equal(calls[1].payload.destination,'owner/private');assert.equal(calls[2].payload.ticket,'signed');
 assert.match(n('result').textContent,/Candidate/);
});
