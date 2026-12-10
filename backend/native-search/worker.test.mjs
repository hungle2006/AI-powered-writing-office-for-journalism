import test from 'node:test';
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {spawnSync} from 'node:child_process';
import worker from './worker.mjs';

const seed='https://example.org/';
const ht=text=>createHash('sha256').update(text).digest('hex');
const k='A'.repeat(48);
const row={id:'a'.repeat(64),url:seed,title:'Example domain',body:'Example domain for illustrative documentation. Tiếng Việt 😀.',
  raw_sha256:'e'.repeat(64),fetched_at:'2026-12-10T01:00:00+00:00'};
row.body_sha256=ht(row.body);
const setup=()=>{
  const db=new DatabaseSync(':memory:');
  db.exec(readFileSync(new URL('./schema.sql',import.meta.url),'utf8'));
  const source=JSON.stringify({schema:'office.native-search-batch.v1',sources:[row]});
  const command=spawnSync('python',['-c',
    "import runpy,sys,json; n=runpy.run_path('backend/native-search/prepare_batch.py'); print(json.dumps(n['ingest_commands'](n['load_source'](sys.stdin.buffer.read()))))"],
    {input:source,encoding:'utf8'});
  assert.equal(command.status,0,command.stderr);
  for(const c of JSON.parse(command.stdout)) db.prepare(c.sql).run(...(c.params??[]));
  return {db, env:{OFFICE_SEARCH_TOKEN:k,SEARCH_DB:{prepare(sql){
    const stmt=db.prepare(sql);
    return {first:async()=>stmt.get()??null,bind:(...a)=>({first:async()=>stmt.get(...a)??null})};
  }}}};
};
const request=(path,obj,credential=k,extra={})=>new Request('https://test.invalid'+path,{
  method:obj===undefined?'GET':'POST',
  headers:{'content-type':'application/json',authorization:'Bearer '+credential,...extra},
  ...(obj!==undefined?{body:JSON.stringify(obj)}:{})
});

test('HTTP Worker and real SQLite FTS5 form a Python-gateway-verifiable receipt',async()=>{
  const {db,env}=setup();
  try {
    assert.equal((await worker.fetch(request('/v1/status',undefined,'wrong'),env)).status,401);
    assert.equal((await worker.fetch(request('/v1/status',undefined,k,{origin:'https://test.invalid'}),env)).status,401);
    assert.equal((await (await worker.fetch(request('/v1/status'),env)).json()).pages,1);
    const query='tieng viet';
    const r=await worker.fetch(request('/v1/research',{query,limit:3}),env);
    assert.equal(r.status,200);
    const data=await r.json();
    assert.equal(data.packet.sources[0].excerpt,row.body);
    const verified=spawnSync('python',['-c',
      "import sys,json; sys.path.insert(0,'web/vercel-office'); from search_gateway import validate; validate('search_research',json.load(sys.stdin),{'query':'tieng viet','limit':3})"],
      {input:JSON.stringify(data),encoding:'utf8'});
    assert.equal(verified.status,0,verified.stderr);
    const noHit=await worker.fetch(request('/v1/research',{query:'gravitational lensing'}),env);
    assert.deepEqual((await noHit.json()).packet.sources,[]);
    const read=await worker.fetch(request('/v1/tools/execute',{name:'web_read',args:{id:row.id,offset:1,length:4}}),env);
    assert.equal((await read.json()).excerpt,'xamp');
  } finally { db.close(); }
});

test('no fetch by caller URL and corrupt copy fails closed',async()=>{
  const {db,env}=setup();
  try {
    assert.equal((await worker.fetch(request('/v1/research',{query:'example',url:seed}),env)).status,400);
    assert.equal((await worker.fetch(request('/v1/research',{query:'x'.repeat(4100)}),env)).status,400);
    assert.equal((await worker.fetch(request('/v1/tools/execute',{name:'not-registered',args:{query:'example'}}),env)).status,400);
    db.prepare("UPDATE native_batch_page SET body='changed'").run();
    assert.equal((await worker.fetch(request('/v1/research',{query:'example'}),env)).status,503);
  } finally { db.close(); }
});
