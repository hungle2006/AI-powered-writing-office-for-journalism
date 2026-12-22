import test from 'node:test';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import {createNativeSearchPanel} from './public/native-search-panel.mjs';

function ncbiReceipt(excerpt,fields={}){
 return {method:'ncbi_pmc_oai_getrecord',title:'Education',url:'https://pmc.ncbi.nlm.nih.gov/articles/PMC9992853/',
   retrieval_url:'https://pmc.ncbi.nlm.nih.gov/api/oai/v1/mh/?verb=GetRecord&identifier=oai%3Apubmedcentral.nih.gov%3A9992853&metadataPrefix=pmc',
   verification:'retrieved_not_fact_verified',license_url:'https://creativecommons.org/licenses/by/4.0/',
   excerpt,offset:0,end:Array.from(excerpt).length,raw_sha256:'a'.repeat(64),document_sha256:'b'.repeat(64),
   excerpt_sha256:createHash('sha256').update(excerpt).digest('hex'),...fields};
}
const owner = '11111111-1111-1111-1111-111111111111';
function memoryStorage(){
 const data=new Map();
 return {getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v),removeItem:k=>data.delete(k),data};
}
const startResult={status:'queued',ticket:'signed',run_id:42,expires_at:2500};
const runnerReady={enabled:true,mode:'private_owned_runner',destination:'owner/private'};
async function sendRunner(panel,n){
 panel.setUser({id:owner});n('mode').value='runner';n('mode').onchange();await n('check').onclick();
 n('query').value='public query';n('query').oninput();n('consent').checked=true;n('consent').onchange();
 return n('run').onclick();
}
function fixture(api, storage=memoryStorage(), now=()=>1000) {
  const nodes = new Map();
  const get = name => {
    if(!nodes.has(name))nodes.set(name,{value:'',disabled:false,checked:false,children:[],
      ownerDocument:{createElement:()=>({})},replaceChildren(...rows){this.children=rows;this.value=''}});
    return nodes.get(name);
  };
  const panel = createNativeSearchPanel(get, api, () => false, storage, now);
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

test('configured sources are not verified online, and partial timeouts do not erase a valid empty response', async()=>{
  const calls=[];
  const {panel,n}=fixture(async(name,payload)=>{
    calls.push(name);
    if(name==='search_live_status')return {enabled:true,storage:'none',providers:['crossref','doaj','wikipedia']};
    return {schema:'office.live-discovery.v1',query:payload.query,storage:'none',results:[],providers:[
      {provider:'crossref',status:'ok',count:0},
      {provider:'doaj',status:'network_timeout',timeout_phase:'response_headers',count:0},
      {provider:'unknown injected source',status:'ok',count:12},
    ]};
  });
  panel.setUser({id:owner});n('mode').value='live';n('mode').onchange();
  await n('check').onclick();
  assert.match(n('status').textContent,/Nguồn được cấu hình: Crossref, DOAJ, Wikipedia.*Chưa kiểm tra phản hồi/);
  assert.deepEqual(calls,['search_live_status']);
  n('query').value='public study';n('query').oninput();n('consent').checked=true;n('consent').onchange();
  await n('run').onclick();await n('run').onclick();
  assert.deepEqual(calls,['search_live_status','search_live']);
  const status=n('status').textContent;
  assert.match(status,/Không có ứng viên từ các nguồn đã phản hồi/);
  assert.match(status,/Crossref: đã phản hồi, không có ứng viên/);
  assert.match(status,/DOAJ: hết thời gian chờ \(chờ phản hồi\)/);
  assert.match(status,/Wikipedia: chưa xác định kết quả/);
  assert.doesNotMatch(status,/injected source/);
});

test('when no source responds successfully, the panel does not say no papers exist',async()=>{
  const {panel,n}=fixture(async(name,payload)=>{
    if(name==='search_live_status')return {enabled:true,storage:'none',providers:['crossref','doaj','europepmc']};
    return {schema:'office.live-discovery.v1',query:payload.query,storage:'none',results:[],providers:[
      {provider:'crossref',status:'http_429',count:0},
      {provider:'doaj',status:'network_timeout',timeout_phase:'raw private URL',count:0},
      {provider:'europepmc',status:'raw server message',count:0},
    ]};
  });
  panel.setUser({id:owner});n('mode').value='live';n('mode').onchange();await n('check').onclick();
  n('query').value='public study';n('query').oninput();n('consent').checked=true;n('consent').onchange();
  await n('run').onclick();
  const status=n('status').textContent;
  assert.match(status,/Chưa có nguồn nào phản hồi thành công; không thể kết luận/);
  assert.match(status,/Crossref: đang giới hạn truy cập/);
  assert.match(status,/DOAJ: hết thời gian chờ/);
  assert.match(status,/Europe PMC: chưa xác định kết quả/);
  assert.doesNotMatch(status,/raw private URL|raw server message/);
});

test('private runner submits exact approved query once, polls without repeating it',async()=>{
 const calls=[];
 const {panel,n}=fixture(async(name,payload)=>{
  calls.push({name,payload});
  if(name==='search_runner_status')return {enabled:true,mode:'private_owned_runner',destination:'owner/private'};
  if(name==='search_runner_start')return startResult;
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

test('reload restores only the same account and never sends a query without a new action',async()=>{
 const storage=memoryStorage(),calls=[];
 const api=async(name,payload)=>{
  calls.push([name,payload]);
  if(name==='search_runner_status')return runnerReady;
  if(name==='search_runner_start')return startResult;
  return {status:'preparing',run_id:42};
 };
 const initial=fixture(api,storage);
 await sendRunner(initial.panel,initial.n);
 const stored=JSON.parse([...storage.data.values()][0]);
 assert.deepEqual(stored,{owner,ticket:'signed',expires:2500});
 assert.doesNotMatch(JSON.stringify(stored),/public query/);
 const other=fixture(api,storage);
 other.panel.setUser({id:'22222222-2222-2222-2222-222222222222'});
 assert.equal(other.n('runner-poll').hidden,true);
 const reload=fixture(api,storage);
 reload.panel.setUser({id:owner});
 assert.equal(reload.n('query').value,'');
 assert.equal(reload.n('consent').checked,false);
 assert.equal(calls.length,2);
 assert.match(reload.n('status').textContent,/khôi phục/);
 await reload.n('runner-poll').onclick();
 assert.deepEqual(calls[2],['search_runner_result',{expected_owner:owner,consent:true,ticket:'signed'}]);
 assert.match(reload.n('status').textContent,/đang chuẩn bị/);
 const expired=fixture(api,storage,()=>2500);
 expired.panel.setUser({id:owner});
 assert.equal(expired.n('runner-poll').hidden,true);
 assert.equal(storage.data.size,0);
 assert.equal(calls.length,3);
});

test('ambiguous dispatch blocks another dispatch in the same tab after reload', async()=>{
 const storage=memoryStorage(),writes=[];
 const api=async(name,payload)=>{
  if(name==='search_runner_status')return runnerReady;
  writes.push(payload);
  throw Error('connection lost');
 };
 const before=fixture(api,storage);
 await sendRunner(before.panel,before.n);
 assert.match(before.n('status').textContent,/Chưa xác định/);
 assert.deepEqual(JSON.parse([...storage.data.values()][0]),{owner,ticket:'',expires:2800});
 const after=fixture(api,storage);
 await sendRunner(after.panel,after.n);
 assert.equal(after.n('run').disabled,true);
 assert.equal(after.n('runner-poll').hidden,true);
 assert.equal(writes.length,1);
});

test('inaccessible tab storage fails closed before sending any job', async()=>{
 const storage={getItem(){throw Error('denied')},setItem(){throw Error('denied')}};
 const calls=[];
 const x=fixture(async name=>{calls.push(name);return runnerReady},storage);
 await sendRunner(x.panel,x.n);
 assert.deepEqual(calls,['search_runner_status']);
 assert.match(x.n('status').textContent,/Chưa gửi công việc/);
});

test('approved static read labels declared metadata separately from the excerpt',async()=>{
 const target='web:https://example.org/article';
 const calls=[];
 const {panel,n}=fixture(async(name,payload)=>{
  calls.push({name,payload});
  if(name==='search_live_status')return {enabled:true,storage:'none',providers:['crossref']};
  return {schema:'office.live-read.v1',target,storage:'none',receipt:{
    title:'Article',url:'https://example.org/article',excerpt:'Saved excerpt text',
    method:'public_static_http',verification:'retrieved_not_fact_verified',
    publication_metadata:{authors:['Nguyễn An'],published_date:'2026-12-10',
      published_date_conflict:false,verification:'page_declared_not_verified'}
  }};
 });
 panel.setUser({id:owner});n('mode').value='live';n('mode').onchange();await n('check').onclick();
 n('read-target').value=target;n('read-target').oninput();n('read-consent').checked=true;n('read-consent').onchange();
 await n('read-run').onclick();
 assert.deepEqual(calls[1],{name:'search_live_read',payload:{expected_owner:owner,consent:true,target}});
 assert.match(n('result').textContent,/do trang khai báo, chưa xác minh\nTác giả: Nguyễn An\nNgày xuất bản: 2026-12-10\n\nSaved excerpt text$/);
 assert.match(n('status').textContent,/chưa kiểm chứng/);
 assert.equal(n('read-consent').checked,false);
});

test('cancelling requires fresh consent, records uncertainty across reload, and only polls later',async()=>{
 const storage=memoryStorage(),calls=[];
 const api=async (name,data)=>{
  calls.push([name,data]);
  if(name==='search_runner_status')return runnerReady;
  if(name==='search_runner_start')return startResult;
  if(name==='search_runner_cancel')throw Error('uncertain response');
  return {status:'cancelled',run_id:42};
 };
 const {panel,n}=fixture(api,storage);
 await sendRunner(panel,n);
 const cancel=n('runner-cancel'),confirm=n('runner-cancel-consent');
 assert.equal(cancel.disabled,true);
 await cancel.onclick();
 assert.equal(calls.length,2);
 confirm.checked=true;confirm.onchange();await cancel.onclick();
 assert.deepEqual(calls[2],['search_runner_cancel',{expected_owner:owner,consent:true,ticket:'signed'}]);
 assert.match(n('status').textContent,/Chưa xác định/);
 assert.equal(confirm.checked,false);
 const restored=fixture(api,storage);
 restored.panel.setUser({id:owner});
 assert.equal(restored.n('runner-cancel').disabled,true);
 assert.match(restored.n('status').textContent,/Bấm Lấy kết quả/);
 await restored.n('runner-cancel').onclick();
 assert.equal(calls.length,3);
 await restored.n('runner-poll').onclick();
 assert.equal(calls[3][0],'search_runner_result');
 assert.match(restored.n('status').textContent,/đã bị hủy/);
 assert.equal(storage.data.size,0);
});

test('archive capture approval is explicit and disabled unless backend reports availability',async()=>{
 const target='warc:CC-MAIN-2025-43:20251016192109:https://example.org/public';
 for(const archive_read of [false,true]){
  const calls=[];
  const {panel,n}=fixture(async(name,data)=>{
   calls.push([name,data]);
   if(name==='search_live_status')return {enabled:true,providers:['crossref'],storage:'none',archive_read};
   return {schema:'office.live-read.v1',target,storage:'none',receipt:{
    method:'common_crawl_warc',title:'Page',url:'https://example.org/public',excerpt:'Historical fixture',
    verification:'archived_excerpt_not_fact_verified',archive:{collection:'CC-MAIN-2025-43',capture_utc:'20251016192109'}}};
  });
  panel.setUser({id:owner});n('mode').value='live';n('mode').onchange();await n('check').onclick();
  assert.equal(n('warc-note').hidden,!archive_read);
  n('read-target').value=target;n('read-target').oninput();
  await n('read-run').onclick();
  assert.equal(calls.length,1);
  n('read-consent').checked=true;n('read-consent').onchange();await n('read-run').onclick();
  if(archive_read){
   assert.deepEqual(calls[1],['search_live_read',{expected_owner:owner,consent:true,target}]);
   assert.match(n('result').textContent,/Mốc chụp UTC: 20251016192109/);
   assert.match(n('status').textContent,/Đoạn trích từ bản lưu; chưa xác minh/);
  }else assert.equal(calls.length,1);
 }
});

test('lookup is not evidence; a mismatched receipt clears previous output without retry',async()=>{
 const url='https://example.org/article',calls=[];
 const {panel,n}=fixture(async(name,data)=>{
  calls.push([name,data]);
  if(name==='search_live_status')return {enabled:true,providers:['crossref'],storage:'none'};
  const lookup=data.target.startsWith('archive:');
  return {schema:'office.live-read.v1',target:data.target,storage:'none',receipt:{
   title:'Fixture',url,excerpt:'Metadata only',method:'common_crawl_index',
   verification:lookup?'lookup_only_not_evidence':'retrieved_not_fact_verified'}};
 });
 panel.setUser({id:owner});n('mode').value='live';n('mode').onchange();await n('check').onclick();
 for(const kind of ['archive','web']){
  n('read-target').value=kind+':'+url;n('read-target').oninput();
  n('read-consent').checked=true;n('read-consent').onchange();await n('read-run').onclick();
  if(kind==='archive'){
   assert.match(n('result').textContent,/Chỉ mục bản lưu Common Crawl/);
   assert.match(n('status').textContent,/không phải bằng chứng/);
  }else{
   assert.equal(n('result').textContent,'');
   assert.match(n('status').textContent,/Không đọc được nguồn/);
  }
 }
 assert.equal(calls.length,3);
});

test('official NCBI read is opt-in and never substitutes for a Europe PMC read',async()=>{
 const target='pmc-ncbi:PMC9992853';
 for(const ncbi_pmc_read of [false,true]){
  const calls=[];
  const {panel,n}=fixture(async(name,data)=>{
   calls.push([name,data]);
   if(name==='search_live_status')return {enabled:true,providers:['europepmc'],storage:'none',ncbi_pmc_read};
   return {schema:'office.live-read.v1',target,storage:'none',receipt:ncbiReceipt('Fixture')};
  });
  panel.setUser({id:owner});n('mode').value='live';n('mode').onchange();await n('check').onclick();
  n('read-target').value=target;n('read-target').oninput();await n('read-run').onclick();
  assert.equal(calls.length,1);
  assert.equal(n('ncbi-note').hidden,!ncbi_pmc_read);
  n('read-consent').checked=true;n('read-consent').onchange();await n('read-run').onclick();
  if(ncbi_pmc_read){
   assert.deepEqual(calls[1],['search_live_read',{expected_owner:owner,consent:true,target}]);
   assert.match(n('result').textContent,/qua NCBI PubMed Central/);
  }else assert.equal(calls.length,1);
 }
});

test('Europe PMC results offer an NCBI read choice with fresh destination-specific consent',async()=>{
 const calls=[];
 const {panel,n}=fixture(async(name,data)=>{
  calls.push([name,data]);
  if(name==='search_live_status')return {enabled:true,providers:['europepmc'],storage:'none',ncbi_pmc_read:true};
  if(name==='search_live')return {schema:'office.live-discovery.v1',query:data.query,storage:'none',
   providers:[{provider:'europepmc',status:'ok'}],results:[
    {title:'Education',url:'https://europepmc.org/articles/PMC9992853',providers:['europepmc'],read_target:'pmc:PMC9992853'},
    {title:'Title only',url:'https://example.org/title',providers:['europepmc']},
    {title:'Conflicting PMC',url:'https://doi.org/10.1234/example',providers:['europepmc'],read_target_status:'conflicting_read_targets',read_target:'pmc:PMC123'}
   ]};
  assert.equal(name,'search_live_read');
  return {schema:'office.live-read.v1',target:data.target,storage:'none',receipt:ncbiReceipt('Article excerpt')};
 });
 panel.setUser({id:owner});n('mode').value='live';n('mode').onchange();await n('check').onclick();
 n('query').value='education';n('query').oninput();n('consent').checked=true;n('consent').onchange();await n('run').onclick();
 const select=n('ncbi-choice'),target='pmc-ncbi:PMC9992853';
 assert.equal(n('ncbi-picker').hidden,false);
 assert.deepEqual(select.children.map(c=>[c.value,c.textContent]),[['','Chọn tên bài'],[target,'Education']]);
 assert.match(n('result').textContent,/Title only/);
 assert.match(n('result').textContent,/Conflicting PMC[\s\S]*Mã đọc không thống nhất/);
 assert.doesNotMatch(n('result').textContent,/pmc:PMC9992853/);
 n('read-target').value='pmc:PMC9992853';n('read-target').oninput();
 n('read-consent').checked=true;n('read-consent').onchange();await n('read-run').onclick();
 assert.equal(calls.length,2);
 select.value=target;select.onchange();
 assert.equal(n('read-target').value,target);
 assert.equal(n('read-consent').checked,false);
 assert.match(n('read-consent-text').textContent,/pmc.ncbi.nlm.nih.gov/);
 await n('read-run').onclick();assert.equal(calls.length,2);
 n('read-consent').checked=true;n('read-consent').onchange();await n('read-run').onclick();
 assert.deepEqual(calls[2],['search_live_read',{expected_owner:owner,consent:true,target}]);
 assert.match(n('result').textContent,/qua NCBI PubMed Central/);
 panel.setUser(null);assert.equal(n('ncbi-picker').hidden,true);
});

test('NCBI receipt shows provenance and rejects mismatched license, offset and excerpt digest',async()=>{
 const target='pmc-ncbi:PMC9992853',calls=[];
 const excerpt='Tóm tắt 𠮷';
 let receipt=ncbiReceipt(excerpt);
 const {panel,n}=fixture(async(name,payload)=>{
   calls.push([name,payload]);
   if(name==='search_live_status')return {enabled:true,providers:['europepmc'],storage:'none',ncbi_pmc_read:true};
   return {schema:'office.live-read.v1',target,storage:'none',receipt};
 });
 panel.setUser({id:owner});n('mode').value='live';n('mode').onchange();await n('check').onclick();
 n('read-target').value=target;n('read-target').oninput();
 async function read(){n('read-consent').checked=true;n('read-consent').onchange();await n('read-run').onclick()}
 await read();
 assert.match(n('result').textContent,/Mã bài: PMC9992853 · Giấy phép: CC BY 4.0/);
 assert.match(n('result').textContent,/Vị trí đoạn trích: 9 ký tự/);
 assert.match(n('result').textContent,new RegExp(receipt.excerpt_sha256));
 assert.match(n('status').textContent,/chưa kiểm chứng, chưa lưu/);
 for(const fields of [{license_url:'https://example.org/license'},{offset:1},{end:excerpt.length},
   {retrieval_url:'https://example.org/'},{excerpt_sha256:'c'.repeat(64)}]){
   receipt=ncbiReceipt(excerpt,fields);
   await read();
   assert.equal(n('result').textContent,'');
   assert.match(n('status').textContent,/không khớp thông tin nguồn/);
 }
 assert.equal(calls.length,7);
});
async function openRunner(panel,n){
 panel.setUser({id:owner});
 n('mode').value='runner';n('mode').onchange();await n('check').onclick();
}

test('cross-device recovery reads checkpoint only, consumes existing consent, and polls only on request',async()=>{
 const calls=[],storage=memoryStorage();
 const {panel,n}=fixture(async(action,data)=>{
   calls.push([action,data]);
   if(action==='search_runner_status')return {...runnerReady,checkpoint_configured:true};
   if(action==='search_runner_recover')return {...startResult,status:'run_known'};
   if(action==='search_runner_result')return {status:'running'};
   assert.fail(action);
 },storage);
 await openRunner(panel,n);
 assert.equal(n('runner-recover').disabled,false);
 n('query').value='never send in recovery';n('query').oninput();
 n('consent').checked=true;n('consent').onchange();
 await n('runner-recover').onclick();
 assert.deepEqual(calls,[['search_runner_status',undefined],['search_runner_recover',{expected_owner:owner,consent:true}]]);
 assert.equal(n('consent').checked,false);
 assert.equal(n('run').disabled,true);
 assert.equal(n('runner-poll').disabled,false);
 assert.equal(n('runner-recover').hidden,true);
 assert.equal([...storage.data.values()][0].includes('never send'),false);
 assert.match(n('status').textContent,/Đã khôi phục mã job/);
 await n('runner-poll').onclick();
 assert.deepEqual(calls.at(-1),['search_runner_result',{expected_owner:owner,consent:true,ticket:'signed'}]);
 assert.match(n('status').textContent,/đang chạy/);
});

test('unknown recovery holds dispatch and no active response preserves the local marker',async()=>{
 let reply={status:'unknown',expires_at:2500};
 const calls=[],storage=memoryStorage();
 const {panel,n}=fixture(async action=>{
   calls.push(action);
   return action==='search_runner_status'?{...runnerReady,checkpoint_configured:true}:reply;
 },storage);
 await openRunner(panel,n);
 await n('runner-recover').onclick();
 assert.match(n('status').textContent,/Chưa xác định/);
 assert.equal(n('runner-poll').disabled,true);
 const snapshot=[...storage.data.values()];
 reply={status:'no_active_checkpoint'};
 await n('runner-recover').onclick();
 assert.deepEqual([...storage.data.values()],snapshot);
 assert.match(n('status').textContent,/Dấu theo dõi trong tab vẫn được giữ/);
 n('query').value='another query';n('query').oninput();n('consent').checked=true;n('consent').onchange();
 await n('run').onclick();
 assert.deepEqual(calls,['search_runner_status','search_runner_recover','search_runner_recover']);
});

test('runner recovery is default-off and stale or malformed receipts do not restore a ticket',async()=>{
 const calls=[],storage=memoryStorage();
 let configured=false,finish;
 const {panel,n}=fixture(action=>{
   calls.push(action);
   if(action==='search_runner_status')return {...runnerReady,checkpoint_configured:configured};
   return new Promise(resolve=>{finish=resolve});
 },storage);
 await openRunner(panel,n);
 assert.equal(n('runner-recover').hidden,true);
 await n('runner-recover').onclick();
 assert.deepEqual(calls,['search_runner_status']);
 configured=true;await n('check').onclick();
 let doing=n('runner-recover').onclick();
 finish({...startResult,status:'run_known',ticket:'bad ticket'});
 await doing;
 assert.match(n('status').textContent,/Chưa đọc được checkpoint/);
 assert.equal(n('runner-poll').hidden,true);
 doing=n('runner-recover').onclick();
 panel.setUser(null);
 finish({...startResult,status:'run_known'});
 await doing;
 assert.equal(storage.data.size,0);
 assert.equal(n('runner-poll').hidden,true);
});

test('Render is independently opted into and both approvals expire between searches', async () => {
  const sent=[];
  const providers=['crossref','searxng_render'];
  const {panel,n}=fixture(async (action,payload)=>{
    if(action==='search_live_status')return {enabled:true,providers,storage:'none'};
    sent.push(payload);
    return {schema:'office.live-discovery.v1',query:payload.query,storage:'none',results:[],
      providers:payload.providers.map(provider=>({provider,status:'ok',count:0}))};
  });
  panel.setUser({id:owner});
  n('mode').value='live';n('mode').onchange();
  await n('check').onclick();
  assert.equal(n('render-option').hidden,false);
  const approve=(query,render)=>{
    n('query').value=query;n('query').oninput();
    n('consent').checked=true;n('consent').onchange();
    n('render-consent').checked=render;
  };
  approve('public query',false);
  await n('run').onclick();
  assert.deepEqual(sent[0].providers,['crossref']);
  assert.equal(Object.hasOwn(sent[0],'render_consent'),false);
  approve('second query',true);
  n('query').value='changed query';n('query').oninput();
  assert.equal(n('render-consent').checked,false);
  await n('run').onclick();
  assert.equal(sent.length,1);
  approve('changed query',true);
  await n('run').onclick();
  assert.deepEqual(sent[1].providers,providers);
  assert.equal(sent[1].render_consent,true);
  assert.equal(n('render-consent').checked,false);
  assert.equal(n('consent').checked,false);
});

test('Browser Run arXiv metadata requires exact consent and does not claim evidence',async()=>{
  const calls=[];
  let enabled=false;
  const target='arxiv-browser:1706.03762';
  const {panel,n}=fixture(async(name,payload)=>{
    calls.push({name,payload});
    if(name==='search_live_status')return {enabled:true,providers:['crossref'],storage:'none',arxiv_browser_read:enabled};
    return {schema:'office.live-read.v1',target,storage:'none',receipt:{method:'cloudflare_browser_run_metadata',
      verification:'lookup_only_not_evidence',title:'Example title',url:'https://arxiv.org/abs/1706.03762',excerpt:'arXiv ID: 1706.03762'}};
  });
  panel.setUser({id:owner});n('mode').value='live';n('mode').onchange();await n('check').onclick();
  n('read-target').value=target;n('read-target').oninput();n('read-consent').checked=true;n('read-consent').onchange();
  assert.equal(n('read-run').disabled,true);
  enabled=true;await n('check').onclick();
  n('read-target').value=target;n('read-target').oninput();n('read-consent').checked=true;n('read-consent').onchange();
  assert.match(n('read-consent-text').textContent,/Cloudflare Browser Run/);assert.equal(n('read-run').disabled,false);
  await n('read-run').onclick();
  assert.deepEqual(calls.at(-1),{name:'search_live_read',payload:{expected_owner:owner,consent:true,target}});
  assert.match(n('result').textContent,/Cloudflare Browser Run/);assert.match(n('status').textContent,/không phải bằng chứng/);
  assert.equal(n('read-run').disabled,true);
});
