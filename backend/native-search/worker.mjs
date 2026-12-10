// Read-only D1 service for snapshots produced by the reviewed GitHub workflow.
const headers = {'content-type':'application/json; charset=utf-8','cache-control':'no-store','x-content-type-options':'nosniff'};
const scope = 'GitHub batch public index; not whole Internet';
const verification = 'retrieved_not_fact_verified';
const encoder = new TextEncoder();
const hash = async str => new Uint8Array(await crypto.subtle.digest('SHA-256', encoder.encode(str)));
const hex = bytes => Array.from(bytes, n=>n.toString(16).padStart(2,'0')).join('');
const reply = (status,body)=>new Response(JSON.stringify(body),{status,headers});
const latest = 'SELECT native_batch_page.* FROM native_batch_page';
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

async function excerpt(row,offset,length) {
  if (row.url!=='https://example.org/' || hex(await hash(row.body))!==row.body_sha256) throw new Error('Invalid stored source');
  const {body,slot: _slot,...data}=row;
  return {...data,offset,excerpt:Array.from(body).slice(offset,offset+length).join(''),verification};
}

function getTerms(query) {
  if (typeof query!=='string'||Array.from(query).length>300||/[\u0000-\u001f\u007f]/u.test(query)) throw new Error('Invalid query');
  return [...new Set(fold(query).match(/[\p{L}\p{N}]+/gu)||[])].slice(0,24);
}

async function indexed(db,terms,length) {
  if (!terms.length) return [];
  const condition=terms.map(word=>'"'+word+'"').join(' AND ');
  const row=await db.prepare(latest+' JOIN native_batch_fts ON native_batch_page.slot=native_batch_fts.rowid WHERE native_batch_fts MATCH ? LIMIT 1').bind(condition).first();
  if(!row)return [];
  const chars=Array.from(row.body);
  let hit=-1;
  const lower=fold(row.body);
  for(const word of terms){ const at=lower.indexOf(word); if(at>=0&&(hit<0||at<hit))hit=at; }
  // Display offsets are always in code points of the stored original body.
  const start=hit<0?0:Math.max(0,Math.min(chars.length,hit)-100);
  return [await excerpt(row,start,length)];
}

export default {
  async fetch(request,env) {
    if (request.headers.has('origin') || !await authenticated(request,env.OFFICE_SEARCH_TOKEN)) return reply(401,{error:'Unauthorized'});
    const url=new URL(request.url);
    if(url.search) return reply(404,{error:'Unknown route'});
    try {
      if(request.method==='GET'&&url.pathname==='/v1/status') {
        const row=await env.SEARCH_DB.prepare('SELECT count(*) AS pages FROM native_batch_page').first();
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
        const row=await env.SEARCH_DB.prepare(latest+' WHERE id=?').bind(args.id).first();
        return row?reply(200,await excerpt(row,args.offset??0,args.length??1200)):reply(404,{error:'Unknown source'});
      }
      if ((!research&&arg.name!=='web_search')||!keys(args,['query','limit'],['query'])
          ||!integer(args.limit??5,1,research?5:20)) return reply(400,{error:'Invalid request'});
      let queryTerms;
      try { queryTerms=getTerms(args.query); } catch { return reply(400,{error:'Invalid query'}); }
      const sources=await indexed(env.SEARCH_DB,queryTerms,research?700:800);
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
