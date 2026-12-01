import test from 'node:test';import assert from 'node:assert/strict';import worker from './worker.mjs';
const enc=new TextEncoder(),b64=x=>Buffer.from(x).toString('base64url');
test('OIDC requires a valid signature and exact preview project identity',async()=>{
 const {publicKey,privateKey}=await crypto.subtle.generateKey({name:'RSASSA-PKCS1-v1_5',modulusLength:2048,publicExponent:new Uint8Array([1,0,1]),hash:'SHA-256'},true,['sign','verify']);
 const jwk=await crypto.subtle.exportKey('jwk',publicKey);Object.assign(jwk,{kid:'unit',alg:'RS256',use:'sig'});
 const now=Math.floor(Date.now()/1000);const claims={iss:'https://oidc.vercel.com/hope-1091',aud:'https://vercel.com/hope-1091',sub:'owner:hope-1091:project:ai-writing-office:environment:preview',owner_id:'team_cDwNiFXDx3DH7rwCumJBDIFz',project_id:'prj_mWPPq0uKhE0ku4H43NXEksHrl8Nt',environment:'preview',iat:now,nbf:now,exp:now+3600};
 const old=globalThis.fetch;globalThis.fetch=async(url)=>{assert.equal(url,claims.iss+'/.well-known/jwks');return Response.json({keys:[jwk]})};
 const env={DB:{prepare(sql){assert.match(sql,/SELECT 1 FROM projects/);return {bind(){return this},async all(){return {results:[]}}}}}};
 async function jwt(p,corrupt=false){const s=b64(JSON.stringify({alg:'RS256',kid:'unit'}))+'.'+b64(JSON.stringify(p));const sig=new Uint8Array(await crypto.subtle.sign('RSASSA-PKCS1-v1_5',privateKey,enc.encode(s)));if(corrupt)sig[0]^=1;return s+'.'+b64(sig)}
 async function call(token){return worker.fetch(new Request('https://worker.example/internal',{method:'POST',headers:{Authorization:'Bearer '+token,'Content-Type':'application/json'},body:JSON.stringify({action:'health'})}),env)}
 try{assert.equal((await call(await jwt(claims))).status,200);assert.equal((await call(await jwt({...claims,exp:now+7200}))).status,200);for(const p of [{...claims,environment:'production'},{...claims,project_id:'another'},{...claims,exp:now-1},{...claims,aud:'wrong'},{...claims,exp:now+7201},{...claims,iat:now+120,nbf:now+120,exp:now+3600},{...claims,nbf:now+120},{...claims,nbf:undefined},{...claims,iat:now+1,exp:now+1},{...claims,nbf:now+3600}])assert.equal((await call(await jwt(p))).status,403);assert.equal((await call(await jwt(claims,true))).status,403);assert.equal((await call('invalid')).status,403)}finally{globalThis.fetch=old}
});
