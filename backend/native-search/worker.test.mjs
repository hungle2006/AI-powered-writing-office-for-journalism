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
    return {first:async()=>stmt.get()??null,bind:(...a)=>({first:async()=>stmt.get(...a)??null,all:async()=>({results:stmt.all(...a)})})};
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

const variant=(source,patch={})=>{
  const s={...source,...patch};
  s.body_sha256=ht(s.body);
  s.id=ht([s.url,s.raw_sha256,s.body_sha256,s.title].join('\n'));
  return s;
};
const urls=[
  'https://api.worldbank.org/v2/country/VNM/indicator/SP.POP.TOTL?date=2024&format=json',
  'https://api.worldbank.org/v2/country/VNM/indicator/SP.DYN.LE00.IN?date=2024&format=json',
];
const population=variant(row,{url:urls[0],title:'Dân số Việt Nam',
  body:'😀'.repeat(120)+'Đa\u0301nh giá dân số Việt Nam'});
const life=variant(row,{url:urls[1],title:'Tuổi thọ Việt Nam',body:'Tuổi thọ Việt Nam, thử nghiệm.'});
const fixture=[variant(row),population,life];
const plan=(sources,schema='office.native-search-batch.v2')=>spawnSync('python',['-c',
  "import runpy,sys,json; n=runpy.run_path('backend/native-search/prepare_batch.py'); print(json.dumps(n['corpus_commands'](n['load_corpus'](sys.stdin.buffer.read()))))"],
  {input:JSON.stringify({schema,sources}),encoding:'utf8'});
const exec=(db,c)=>db.prepare(c.sql).run(...c.params);
test('reviewed corpus ranks real FTS matches, preserves Unicode coordinates and honors limits',async()=>{
  const {db,env}=setup();
  env.SEARCH_CORPUS_VERSION='2';
  try {
    const p=plan([{...fixture[0],fetched_at:'2026-12-11T16:00:00+00:00'},population,life]);
    assert.equal(p.status,0,p.stderr);
    db.prepare('UPDATE native_batch_page SET id=?').run(fixture[0].id);
    for(const c of JSON.parse(p.stdout)) exec(db,c);
    assert.equal((await (await worker.fetch(request('/v1/status'),env)).json()).pages,3);
    for (const query of ['đánh giá','danh gia']) {
      const {packet}=await (await worker.fetch(request('/v1/research',{query,limit:1}),env)).json();
      assert.equal(packet.sources.length,1);
      assert.equal(packet.sources[0].offset,20);
      assert.equal(packet.sources[0].excerpt,Array.from(population.body).slice(20).join(''));
      assert.equal(packet.sources[0].url,population.url);
    }
    const {packet}=await (await worker.fetch(request('/v1/research',{query:'viet nam',limit:2}),env)).json();
    assert.deepEqual(new Set(packet.sources.map(s=>s.id)),new Set([life.id,population.id]));
    const limited=await (await worker.fetch(request('/v1/research',{query:'viet nam',limit:1}),env)).json();
    assert.equal(limited.packet.sources.length,1);
    const old=await worker.fetch(request('/v1/tools/execute',{name:'web_read',args:{id:fixture[0].id}}),env);
    assert.equal((await old.json()).fetched_at,row.fetched_at);
  } finally { db.close(); }
});

test('long ASCII excerpt offset preserves the earliest term and original bytes',async()=>{
  const {db,env}=setup();
  env.SEARCH_CORPUS_VERSION='2';
  try {
    const ascii=variant(population,{body:'x '.repeat(150)+'earliest '+ 'z '.repeat(200)+'latest tail'});
    const p=plan([fixture[0],ascii,life]);
    assert.equal(p.status,0,p.stderr);
    for(const c of JSON.parse(p.stdout))exec(db,c);
    const result=await worker.fetch(request('/v1/research',{query:'latest earliest',limit:1}),env);
    assert.equal(result.status,200);
    const source=(await result.json()).packet.sources[0];
    assert.equal(source.offset,200);
    assert.equal(source.excerpt,Array.from(ascii.body).slice(200).join(''));
    assert.equal(source.body_sha256,ascii.body_sha256);
  } finally {db.close();}
});

test('incomplete activation leaves the previous corpus and snapshots readable',async()=>{
  const {db,env}=setup();
  env.SEARCH_CORPUS_VERSION='2';
  try {
    const valid=plan(fixture);
    assert.equal(valid.status,0,valid.stderr);
    for(const c of JSON.parse(valid.stdout)) exec(db,c);
    assert.notEqual(plan(fixture.slice(0,2)).status,0);
    assert.notEqual(plan([fixture[0],{...population,id:'ff'.repeat(32)},life]).status,0);
    assert.notEqual(plan([fixture[0],life,life]).status,0);
    const newPop=variant(population,{body:'Cập nhật dân số Việt Nam.'});
    const refreshed=plan([fixture[0],newPop,life]);
    assert.equal(refreshed.status,0,refreshed.stderr);
    const commands=JSON.parse(refreshed.stdout);
    assert.equal(exec(db,commands.at(-2)).changes,0);
    assert.equal(exec(db,commands.at(-1)).changes,0);
    assert.equal((await (await worker.fetch(request('/v1/research',{query:'danh gia'}),env)).json()).packet.sources[0].id,population.id);
    for(const command of commands) exec(db,command);
    assert.equal((await (await worker.fetch(request('/v1/research',{query:'cap nhat'}),env)).json()).packet.sources[0].id,newPop.id);
    const old=await worker.fetch(request('/v1/tools/execute',{name:'web_read',args:{id:population.id}}),env);
    assert.equal((await old.json()).excerpt,population.body);
  } finally { db.close(); }
});

test('refresh keeps BM25 statistics active-only while old snapshots remain readable and reactivate',async()=>{
  const {db,env}=setup();
  env.SEARCH_CORPUS_VERSION='2';
  try {
    const apply=sources=>{
      const p=plan(sources);
      assert.equal(p.status,0,p.stderr);
      db.exec('BEGIN');
      try {
        for(const command of JSON.parse(p.stdout)) exec(db,command);
        db.exec('COMMIT');
      } catch(e) {
        db.exec('ROLLBACK');
        throw e;
      }
    };
    const counts=()=>[
      db.prepare('SELECT count(*) AS n FROM native_corpus_fts').get().n,
      db.prepare('SELECT count(*) AS n FROM native_corpus_snapshot').get().n
    ];
    const ranked=()=>db.prepare(`SELECT s.id,bm25(native_corpus_fts,4,1) AS score FROM native_corpus_fts
      JOIN native_corpus_snapshot s ON s.seq=native_corpus_fts.rowid
      WHERE native_corpus_fts MATCH 'viet AND nam' ORDER BY score,s.url`).all();
    apply(fixture);
    const baseline=ranked();
    assert.equal(baseline.length,2);
    assert.deepEqual(counts(),[3,3]);
    const refreshed=variant(population,{body:'Dân số Việt Nam. '.repeat(110)});
    const refreshedAt='2026-12-11T18:00:00+00:00';
    apply([fixture[0],{...refreshed,fetched_at:refreshedAt},life]);
    assert.deepEqual(counts(),[3,4]);
    assert.deepEqual(new Set(ranked().map(x=>x.id)),new Set([life.id,refreshed.id]));
    const lateCleanup=JSON.parse(plan(fixture).stdout).at(-1);
    assert.equal(exec(db,lateCleanup).changes,0);
    assert.deepEqual(counts(),[3,4]);
    const archived=await worker.fetch(request('/v1/tools/execute',{name:'web_read',args:{id:population.id}}),env);
    assert.equal(archived.status,200);
    assert.equal((await archived.json()).excerpt,population.body);
    apply(fixture);
    assert.deepEqual(counts(),[3,4]);
    assert.deepEqual(ranked(),baseline);
    const restored=await worker.fetch(request('/v1/tools/execute',{name:'web_read',args:{id:refreshed.id}}),env);
    const packet=await restored.json();
    assert.equal(packet.fetched_at,refreshedAt);
    assert.equal(packet.body_sha256,refreshed.body_sha256);
    assert.equal(packet.excerpt,Array.from(refreshed.body).slice(0,1200).join(''));
  } finally { db.close(); }
});

test('v3 requires the reviewed VGP URL in order, while v2 can be reactivated',async()=>{
  const {db,env}=setup();
  env.SEARCH_CORPUS_VERSION='2'; // same Worker routing, additive corpus only
  const vgp=variant(row,{
    url:'https://en.baochinhphu.vn/viet-nams-population-ranks-third-in-southeast-asia-111250107151701807.htm',
    title:'Điều tra giữa kỳ VGP',body:'Điều tra giữa kỳ. Dân số tại ngày 1/4/2024.'
  });
  const v3='office.native-search-batch.v3';
  const status=async()=>(await (await worker.fetch(request('/v1/status'),env)).json()).pages;
  try {
    assert.notEqual(plan(fixture,v3).status,0);
    assert.notEqual(plan([...fixture,life],v3).status,0);
    assert.notEqual(plan([...fixture,vgp]).status,0);
    for(const corpus of [plan(fixture),plan([...fixture,vgp],v3)]){
      assert.equal(corpus.status,0,corpus.stderr);
      for(const c of JSON.parse(corpus.stdout))exec(db,c);
    }
    assert.equal(await status(),4);
    const {packet}=await (await worker.fetch(request('/v1/research',{query:'dieu tra giua ky',limit:1}),env)).json();
    assert.equal(packet.sources[0].url,vgp.url);
    assert.equal(packet.sources[0].verification,'retrieved_not_fact_verified');
    for(const c of JSON.parse(plan(fixture).stdout))exec(db,c);
    assert.equal(await status(),3);
    const old=await worker.fetch(request('/v1/tools/execute',{name:'web_read',args:{id:vgp.id}}),env);
    assert.equal((await old.json()).body_sha256,vgp.body_sha256);
  } finally { db.close(); }
});

test('v4 adds four approved API records and can restore v3 atomically',async()=>{
  const {db,env}=setup();env.SEARCH_CORPUS_VERSION='2';
  const vgp=variant(row,{url:'https://en.baochinhphu.vn/viet-nams-population-ranks-third-in-southeast-asia-111250107151701807.htm',title:'VGP',body:'Điều tra giữa kỳ'});
  const v3=[...fixture,vgp];
  const extras=['NY.GDP.PCAP.CD','NY.GDP.MKTP.KD.ZG','EG.ELC.ACCS.ZS','IT.NET.USER.ZS'].map((key,i)=>variant(row,{
    url:'https://api.worldbank.org/v2/country/VNM/indicator/'+key+'?date=2024&format=json',
    title:key,body:i===3?'Sử dụng Internet Việt Nam':'Chỉ số thử nghiệm '+key
  }));
  const schema='office.native-search-batch.v4';
  const apply=p=>{assert.equal(p.status,0,p.stderr);db.exec('BEGIN');try{for(const c of JSON.parse(p.stdout))exec(db,c);db.exec('COMMIT')}catch(e){db.exec('ROLLBACK');throw e}};
  try{
    apply(plan(v3,'office.native-search-batch.v3'));
    assert.notEqual(plan([...v3,...extras.slice(1)],schema).status,0);
    assert.notEqual(plan([...v3,...extras.slice(0,3),{...extras[3],url:'https://unreviewed.example.org/'}],schema).status,0);
    apply(plan([...v3,...extras],schema));
    assert.equal((await (await worker.fetch(request('/v1/status'),env)).json()).pages,8);
    const result=await (await worker.fetch(request('/v1/research',{query:'su dung internet'}),env)).json();
    assert.equal(result.packet.sources[0].url,extras[3].url);
    apply(plan(v3,'office.native-search-batch.v3'));
    assert.equal((await (await worker.fetch(request('/v1/status'),env)).json()).pages,4);
    assert.equal((await (await worker.fetch(request('/v1/tools/execute',{name:'web_read',args:{id:extras[3].id}}),env)).json()).excerpt,extras[3].body);
  }finally{db.close()}
});
