import {rank} from './rank.mjs';
import {RANKING_KEY_SHA256} from './auth-digest.mjs';
function reply(status,obj){return {status,headers:{'content-type':'application/json','cache-control':'no-store'},body:JSON.stringify(obj)}}
async function digest(value){const h=crypto.createHash('sha256'); h.update(value);return Array.from(new Uint8Array(h.digest()),b=>b.toString(16).padStart(2,'0')).join('')}
function equal(a,b){if(a.length!==b.length)return false;let diff=0;for(let i=0;i<a.length;i++)diff|=a.charCodeAt(i)^b.charCodeAt(i);return diff===0}
export async function handleRequest(req){
 const path=req.uri.split('?')[0].replace(/^https?:\/\/[^/]+/,'');
 if(req.method==='GET'&&path==='/health')return reply(200,{service:'office-evidence-ranking',ready:true,runtime:'wasm-js',schema:'office.evidence.rank-receipts.v1'});
 if(req.method!=='POST'||path!=='/rank-receipts')return reply(404,{error:'not_found'});
 const auth=req.headers.authorization||req.headers.Authorization||'';
 if(typeof auth!=='string'||auth.length>160||!auth.startsWith('Bearer ')||!equal(await digest(auth.slice(7)),RANKING_KEY_SHA256))return reply(401,{error:'unauthorized'});
 if(!req.body||req.body.byteLength>96000)return reply(400,{error:'invalid_request'});
 try{const raw=new TextDecoder().decode(req.body);if(raw.includes('\ufffd'))throw Error('invalid_utf8');return reply(200,await rank(JSON.parse(raw),digest))}catch(e){return reply(400,{error:'invalid_request'})}
}
