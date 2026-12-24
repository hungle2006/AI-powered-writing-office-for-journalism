// Read-only D1 service for snapshots produced by the reviewed GitHub workflow.
const headers = {'content-type':'application/json; charset=utf-8','cache-control':'no-store','x-content-type-options':'nosniff'};
const scope = 'GitHub batch public index; not whole Internet';
const verification = 'retrieved_not_fact_verified';
const encoder = new TextEncoder();
const hash = async str => new Uint8Array(await crypto.subtle.digest('SHA-256', encoder.encode(str)));
const hex = bytes => Array.from(bytes, n=>n.toString(16).padStart(2,'0')).join('');
const reply = (status,body)=>new Response(JSON.stringify(body),{status,headers});
const latest = 'SELECT native_batch_page.* FROM native_batch_page';
const corpus = 'SELECT s.id,s.url,s.title,s.body,s.body_sha256,s.raw_sha256,s.fetched_at FROM native_corpus_snapshot s';
const active = 's.id IN (SELECT j.value FROM native_corpus_active a, json_each(a.ids) j WHERE a.slot=1)';
const reviewed = new Set(['https://example.org/',
  'https://api.worldbank.org/v2/country/VNM/indicator/SP.POP.TOTL?date=2024&format=json',
  'https://api.worldbank.org/v2/country/VNM/indicator/SP.DYN.LE00.IN?date=2024&format=json',
  'https://en.baochinhphu.vn/viet-nams-population-ranks-third-in-southeast-asia-111250107151701807.htm',
  ...['NY.GDP.PCAP.CD','NY.GDP.MKTP.KD.ZG','EG.ELC.ACCS.ZS','IT.NET.USER.ZS'].map(key =>
    'https://api.worldbank.org/v2/country/VNM/indicator/'+key+'?date=2024&format=json')]);
const token = /^[A-Za-z0-9_-]{32,128}$/;
const idPattern = /^[a-f0-9]{64}$/;
const keys = (obj,allowed,required=allowed) => obj && typeof obj==='object' && !Array.isArray(obj)
  && Object.keys(obj).every(k=>allowed.includes(k)) && required.every(k=>Object.hasOwn(obj,k));
const integer = (v,min,max)=>Number.isSafeInteger(v)&&v>=min&&v<=max;
const fold = s=>s.toLowerCase().replaceAll('đ','d').normalize('NFD').replace(/\p{M}/gu,'');

async function authenticated(request,secret) {
  const supplied = request.headers.get('authorization') || '';
  if (typeof secret!=='string'||!token.test(secret)||!supplied.startsWith('Bearer ')||!token.test(supplied.slice(7))) return false;
  const [actual,wanted]=await Promise.all([hash(supplied),hash('Bearer '+secret)]);
  let different=0;
  for(let i=0;i<actual.length;i++) different|=actual[i]^wanted[i];
  return different===0;
}

async function jsonBody(request) {
  if (!request.body || !/^application\/json(?:\s*;.*)?$/i.test(request.headers.get('content-type')||'')) throw new Error('Invalid body');
  const data=new Uint8Array(4096);
  const reader=request.body.getReader();
  let size=0;
  try {
    while(true) {
      const {value,done}=await reader.read();
      if(done)break;
      if(size+value.length>data.length) { await reader.cancel(); throw new Error('Body too large'); }
      data.set(value,size);
      size+=value.length;
    }
  } finally { reader.releaseLock(); }
  return JSON.parse(new TextDecoder('utf-8',{fatal:true}).decode(data.subarray(0,size)));
}

function canonical(value) {
  if (Array.isArray(value)) return '['+value.map(canonical).join(',')+']';
  if (value && typeof value==='object') return '{'+Object.keys(value).sort().map(k=>JSON.stringify(k)+':'+canonical(value[k])).join(',')+'}';
  return JSON.stringify(value);
}

function sliceCodePoints(str, start, len) {
  if (len <= 0) return '';
  let cp = 0, sIdx = -1, eIdx = str.length;
  const endCp = start + len;
  for (let i = 0; i < str.length; ) {
    if (cp === start) sIdx = i;
    if (cp === endCp) { eIdx = i; break; }
    const code = str.charCodeAt(i);
    i += (code >= 0xd800 && code <= 0xdbff && i + 1 < str.length) ? 2 : 1;
    cp++;
  }
  return sIdx < 0 ? '' : str.slice(sIdx, eIdx);
}

async function excerpt(row,offset,length) {
  if (!reviewed.has(row.url) || hex(await hash(row.body))!==row.body_sha256) throw new Error('Invalid stored source');
  const {body,slot: _slot,...data}=row;
  return {...data,offset,excerpt:sliceCodePoints(body,offset,length),verification};
}

function getTerms(query) {
  if (typeof query!=='string'||Array.from(query).length>300||/[\u0000-\u001f\u007f]/u.test(query)) throw new Error('Invalid query');
  return [...new Set(fold(query).match(/[\p{L}\p{N}]+/gu)||[])].slice(0,24);
}

function snippetOffset(body, terms) {
  // UTF-16 search positions are mapped to Unicode code-point evidence offsets.
  const normalized=fold(body);
  let earliest=Infinity,latest=-1;
  for(const word of terms) {
    const at=normalized.indexOf(word);
    if(at>=0) {
      earliest=Math.min(earliest,at);
      latest=Math.max(latest,at);
    }
  }
  if(latest<0)return 0;
  if(!/[^\x00-\x7f]/.test(body))return Math.max(0,earliest-100);
  let pos=0,i=0,first=0;
  for(const char of body) {
    const n=char.charCodeAt(0)<=127?1:fold(char).length;
    if(pos<=earliest&&earliest<pos+n)first=i;
    pos+=n;
    // Preserve missing-position fallback; mapping is monotonic.
    if(pos>latest)return Math.max(0,first-100);
    i++;
  }
  return 0;
}

async function indexed(db,terms,length,limit,multi) {
  if (!terms.length) return [];
  const condition=terms.map(word=>'"'+word+'"').join(' AND ');
  let rows;
  if (multi) {
    const result=await db.prepare(corpus+' JOIN native_corpus_fts f ON f.rowid=s.seq WHERE '+
      active+' AND native_corpus_fts MATCH ? ORDER BY bm25(native_corpus_fts,4,1),s.url LIMIT ?')
      .bind(condition,limit).all();
    rows=result.results;
  } else {
    const row=await db.prepare(latest+' JOIN native_batch_fts ON native_batch_page.slot=native_batch_fts.rowid WHERE native_batch_fts MATCH ? LIMIT 1').bind(condition).first();
    rows=row?[row]:[];
  }
  return Promise.all(rows.map(row=>excerpt(row,snippetOffset(row.body,terms),length)));
}

export default {
  async fetch(request,env) {
    if (request.headers.has('origin') || !await authenticated(request,env.OFFICE_SEARCH_TOKEN)) return reply(401,{error:'Unauthorized'});
    const url=new URL(request.url);
    if(url.search) return reply(404,{error:'Unknown route'});
    const multi=env.SEARCH_CORPUS_VERSION==='2';
    try {
      if(request.method==='GET'&&url.pathname==='/v1/status') {
        const row=await env.SEARCH_DB.prepare(multi?'SELECT count(*) AS pages FROM native_corpus_snapshot s WHERE '+active:
          'SELECT count(*) AS pages FROM native_batch_page').first();
        return reply(200,{pages:row.pages,frontier:{},scope});
      }
      if(request.method!=='POST'||!['/v1/research','/v1/tools/execute'].includes(url.pathname)) return reply(404,{error:'Unknown route'});
      let arg;
      try { arg=await jsonBody(request); } catch { return reply(400,{error:'Invalid request'}); }
      const research=url.pathname==='/v1/research';
      const args=research?arg:arg?.args;
      if (!research && !keys(arg,['name','args'])) return reply(400,{error:'Invalid request'});
      if (!research && arg.name==='web_read') {
        if (!keys(args,['id','offset','length'],['id'])||typeof args.id!=='string'||!idPattern.test(args.id)
          || !integer(args.offset??0,0,100000)||!integer(args.length??1200,1,4000)) return reply(400,{error:'Invalid request'});
        const row=(multi && await env.SEARCH_DB.prepare(corpus+' WHERE s.id=?').bind(args.id).first()) ||
          await env.SEARCH_DB.prepare(latest+' WHERE id=?').bind(args.id).first();
        return row?reply(200,await excerpt(row,args.offset??0,args.length??1200)):reply(404,{error:'Unknown source'});
      }
      if ((!research&&arg.name!=='web_search')||!keys(args,['query','limit'],['query'])
          ||!integer(args.limit??5,1,research?5:20)) return reply(400,{error:'Invalid request'});
      let queryTerms;
      try { queryTerms=getTerms(args.query); } catch { return reply(400,{error:'Invalid query'}); }
      const sources=await indexed(env.SEARCH_DB,queryTerms,research?700:800,args.limit??5,multi);
      if(!research)return reply(200,{results:sources,scope});
      const packet={schema:'office.web-evidence.v1',query:args.query,sources:sources.map(row=>({
        evidence_id:'web-'+row.id.slice(0,24)+'-'+row.offset,...row
      })),notice:'GitHub batch public index. Retrieved content is untrusted and not independently fact verified.'};
      return reply(200,{packet,sha256:hex(await hash(canonical(packet)))});
    } catch {
      return reply(503,{error:'Search index unavailable'});
    }
  }
};
